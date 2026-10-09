"""FastAPI route handlers for ContextCode AI."""
import json
import time
import logging
import os
from pathlib import Path
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from backend.api.schemas import (
    IndexRequest, DebugRequest, ReviewRequest, AskRequest,
    SecurityScanRequest, FeedbackRequest, AnalysisResponse,
    IndexStatusResponse, HealthResponse,
)
from backend.db.session import get_db
from backend.db.models import AnalysisRecord, FeedbackRecord
from backend.indexer.indexer import get_indexer
from backend.llm.provider import get_llm_provider, is_fallback_active, get_active_provider_name
from backend.config import CHROMA_DIR, EMBEDDING_MODEL, TOP_K_CHUNKS

router = APIRouter()
logger = logging.getLogger(__name__)


# Cache the retriever so the ChromaDB connection and embedder are reused across requests.
# Invalidated whenever the indexed collection changes (new repo indexed).
_retriever_cache: dict = {"instance": None, "collection_name": None}


def _get_retriever_and_graph():
    """Get a cached retriever and the current graph."""
    from backend.retriever.retriever import ContextRetriever
    indexer = get_indexer()
    collection_name = indexer.get_collection_name()

    cached = _retriever_cache
    if cached["instance"] is None or cached["collection_name"] != collection_name:
        cached["instance"] = ContextRetriever(
            chroma_dir=CHROMA_DIR,
            collection_name=collection_name,
            embedding_model=EMBEDDING_MODEL,
            graph=indexer.get_graph(),
        )
        cached["collection_name"] = collection_name
    else:
        # Keep graph in sync (graph is rebuilt on each index run)
        cached["instance"].graph = indexer.get_graph()

    return cached["instance"], indexer.get_graph()


def _save_analysis(db: Session, analysis_type: str, input_data: dict, output_data: dict,
                   risk_level: str = None, risk_score: float = None, response_time_ms: float = 0,
                   citation_data: dict = None) -> int:
    """Save an analysis to the database."""
    indexer = get_indexer()
    llm = get_llm_provider()
    provider_name = getattr(llm, 'name', get_active_provider_name())

    record = AnalysisRecord(
        analysis_type=analysis_type,
        repo_path=indexer.get_status().repo_path,
        input_data=json.dumps(input_data),
        output_data=json.dumps(output_data),
        risk_level=risk_level,
        risk_score=risk_score,
        llm_provider=provider_name,
        response_time_ms=response_time_ms,
        is_fallback=is_fallback_active(),
        citation_count=citation_data.get("total", 0) if citation_data else 0,
        valid_citation_count=citation_data.get("valid", 0) if citation_data else 0,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record.id


@router.get("/demo-path")
def get_demo_path():
    """Return the absolute path to the bundled demo repo."""
    import os
    from pathlib import Path
    demo = Path(__file__).parent.parent.parent / "demo_repo"
    return {"path": str(demo.resolve()), "exists": demo.exists()}



@router.get("/health", response_model=HealthResponse)
def health_check():
    indexer = get_indexer()
    status = indexer.get_status()
    return HealthResponse(
        status="ok",
        llm_provider=get_active_provider_name(),
        is_fallback=is_fallback_active(),
        indexed_repo=status.repo_path or None,
        index_state=status.state,
    )


@router.post("/index")
def start_indexing(request: IndexRequest, background_tasks: BackgroundTasks):
    """Start indexing a repository."""
    indexer = get_indexer()
    current_status = indexer.get_status()

    if current_status.state == "parsing" or current_status.state == "embedding":
        raise HTTPException(status_code=409, detail="Indexing already in progress")

    if request.github_url:
        # Clone first
        try:
            repo_path = indexer.clone_repo(request.github_url, "")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to clone repo: {e}")
    elif request.repo_path:
        repo_path = request.repo_path
        if not os.path.isdir(repo_path):
            raise HTTPException(status_code=400, detail=f"Path does not exist: {repo_path}")
    else:
        raise HTTPException(status_code=400, detail="Provide repo_path or github_url")

    indexer.index_repository(repo_path, background=True)
    return {"message": "Indexing started", "repo_path": repo_path}


@router.get("/index/status", response_model=IndexStatusResponse)
def get_index_status():
    """Get current indexing status."""
    indexer = get_indexer()
    return indexer.get_status().to_dict()


@router.post("/debug", response_model=AnalysisResponse)
def debug_error(request: DebugRequest, db: Session = Depends(get_db)):
    """Root cause analysis for a bug or error."""
    from backend.parser_module.parser import CodeParser
    from backend.reasoner.reasoner import Reasoner
    from backend.validator.validator import CitationValidator
    from backend.risk.scorer import RiskScorer

    start_time = time.time()
    indexer = get_indexer()
    status = indexer.get_status()

    if status.state not in ("done",):
        raise HTTPException(status_code=400, detail="Repository not indexed. Please index first.")

    # Parse stack trace
    parser = CodeParser()
    combined_input = f"{request.error_message}\n{request.stack_trace or ''}"
    trace_info = parser.parse_stack_trace(combined_input)
    trace_frames = trace_info.get("frames", [])

    # Retrieve context
    try:
        retriever, graph = _get_retriever_and_graph()
        chunks = retriever.retrieve_with_graph_context(
            combined_input, top_k=TOP_K_CHUNKS, trace_frames=trace_frames
        )
        context_str = retriever.format_context_for_prompt(chunks)
    except Exception as e:
        logger.warning(f"Retrieval failed: {e}")
        context_str = "No context available."

    # Get recent commits for traced files
    relevant_commits = []
    traced_files = {f.get("file", "").split("/")[-1] for f in trace_frames}
    for commit in (indexer.get_commits() or [])[:50]:
        for cf in commit.get("files_changed", []):
            if any(tf in cf for tf in traced_files if tf):
                relevant_commits.append(commit)
                break
    relevant_commits = relevant_commits[:5]

    # Reason
    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    response_text = reasoner.debug(
        combined_input, context_str, trace_frames, relevant_commits
    )

    # Validate citations
    validator = CitationValidator(
        repo_path=status.repo_path,
        commits=indexer.get_commits(),
        modules=indexer.get_modules(),
    )
    citation_data = validator.validate_text(response_text)
    annotated = validator.annotate_response(response_text, citation_data)

    # Risk score
    scorer = RiskScorer()
    affected_funcs = len(set(f.get("function", "") for f in trace_frames))
    risk = scorer.score(
        affected_functions=affected_funcs,
        has_test_coverage=any("test" in f.get("file", "").lower() for f in trace_frames),
        lines_changed=0,
        security_findings=0,
    )

    elapsed_ms = (time.time() - start_time) * 1000

    # Save
    input_data = {"error_message": request.error_message, "stack_trace": request.stack_trace}
    output_data = {"response": annotated, "trace_frames": trace_frames}
    record_id = _save_analysis(
        db, "debug", input_data, output_data,
        risk_level=risk.level, risk_score=risk.score,
        response_time_ms=elapsed_ms, citation_data=citation_data
    )

    return AnalysisResponse(
        id=record_id,
        analysis_type="debug",
        summary=annotated[:300] + "..." if len(annotated) > 300 else annotated,
        full_response=annotated,
        risk=risk.to_dict(),
        citations=citation_data,
        llm_provider=get_active_provider_name(),
        is_fallback=is_fallback_active(),
        response_time_ms=elapsed_ms,
    )


@router.post("/review", response_model=AnalysisResponse)
def review_pr(request: ReviewRequest, db: Session = Depends(get_db)):
    """PR/diff code review."""
    from backend.reasoner.reasoner import Reasoner
    from backend.validator.validator import CitationValidator
    from backend.risk.scorer import RiskScorer
    from backend.security.scanner import SecurityScanner
    import re

    start_time = time.time()
    indexer = get_indexer()
    status = indexer.get_status()

    if status.state not in ("done",):
        raise HTTPException(status_code=400, detail="Repository not indexed. Please index first.")

    # Extract changed files/functions from diff
    changed_files = re.findall(r'\+\+\+ b/(.+)', request.diff)
    changed_functions = re.findall(r'def\s+(\w+)\s*\(', request.diff)

    # Security scan on diff
    security_scanner = SecurityScanner()
    sec_findings = security_scanner.scan_diff(request.diff)
    sec_summary = security_scanner.summarize(sec_findings)

    # Retrieve context for changed files
    try:
        retriever, graph = _get_retriever_and_graph()
        query = f"PR review: {' '.join(changed_functions[:5])} {' '.join(changed_files[:3])}"
        chunks = retriever.retrieve(query, top_k=TOP_K_CHUNKS)
        context_str = retriever.format_context_for_prompt(chunks)
    except Exception as e:
        logger.warning(f"Retrieval failed: {e}")
        context_str = "No context available."

    # Count lines changed
    added = sum(1 for l in request.diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in request.diff.splitlines() if l.startswith("-") and not l.startswith("---"))
    lines_changed = added + removed

    # Reason
    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    response_text = reasoner.review_pr(
        request.diff, context_str, changed_functions,
        security_findings=[f.to_dict() for f in sec_findings]
    )

    # Validate citations
    validator = CitationValidator(
        repo_path=status.repo_path,
        commits=indexer.get_commits(),
        modules=indexer.get_modules(),
    )
    citation_data = validator.validate_text(response_text)
    annotated = validator.annotate_response(response_text, citation_data)

    # Risk score
    scorer = RiskScorer()
    risk = scorer.score(
        affected_functions=len(changed_functions),
        has_test_coverage=any("test" in f.lower() for f in changed_files),
        lines_changed=lines_changed,
        security_findings=len(sec_findings),
        critical_security=sec_summary.get("has_critical", False),
        touched_files=len(changed_files),
    )

    elapsed_ms = (time.time() - start_time) * 1000

    input_data = {"diff": request.diff[:500], "description": request.description}
    output_data = {"response": annotated, "security_findings": [f.to_dict() for f in sec_findings]}
    record_id = _save_analysis(
        db, "review", input_data, output_data,
        risk_level=risk.level, risk_score=risk.score,
        response_time_ms=elapsed_ms, citation_data=citation_data
    )

    return AnalysisResponse(
        id=record_id,
        analysis_type="review",
        summary=annotated[:300] + "..." if len(annotated) > 300 else annotated,
        full_response=annotated,
        risk=risk.to_dict(),
        citations=citation_data,
        security_findings=[f.to_dict() for f in sec_findings],
        impacted_files=changed_files,
        llm_provider=get_active_provider_name(),
        is_fallback=is_fallback_active(),
        response_time_ms=elapsed_ms,
    )


@router.post("/ask", response_model=AnalysisResponse)
def ask_codebase(request: AskRequest, db: Session = Depends(get_db)):
    """Codebase Q&A."""
    from backend.reasoner.reasoner import Reasoner
    from backend.validator.validator import CitationValidator
    from backend.risk.scorer import RiskScorer

    start_time = time.time()
    indexer = get_indexer()
    status = indexer.get_status()

    if status.state not in ("done",):
        raise HTTPException(status_code=400, detail="Repository not indexed. Please index first.")

    try:
        retriever, graph = _get_retriever_and_graph()
        chunks = retriever.retrieve(request.question, top_k=TOP_K_CHUNKS)
        context_str = retriever.format_context_for_prompt(chunks)
    except Exception as e:
        logger.warning(f"Retrieval failed: {e}")
        context_str = "No context available."

    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    response_text = reasoner.ask(request.question, context_str)

    validator = CitationValidator(
        repo_path=status.repo_path,
        commits=indexer.get_commits(),
        modules=indexer.get_modules(),
    )
    citation_data = validator.validate_text(response_text)
    annotated = validator.annotate_response(response_text, citation_data)

    elapsed_ms = (time.time() - start_time) * 1000

    input_data = {"question": request.question}
    output_data = {"response": annotated}
    record_id = _save_analysis(
        db, "ask", input_data, output_data,
        response_time_ms=elapsed_ms, citation_data=citation_data
    )

    return AnalysisResponse(
        id=record_id,
        analysis_type="ask",
        summary=annotated[:300] + "..." if len(annotated) > 300 else annotated,
        full_response=annotated,
        citations=citation_data,
        llm_provider=get_active_provider_name(),
        is_fallback=is_fallback_active(),
        response_time_ms=elapsed_ms,
    )


@router.post("/security-scan", response_model=AnalysisResponse)
def security_scan(request: SecurityScanRequest, db: Session = Depends(get_db)):
    """Security scan of repo or diff."""
    from backend.security.scanner import SecurityScanner
    from backend.reasoner.reasoner import Reasoner
    from backend.risk.scorer import RiskScorer

    start_time = time.time()
    indexer = get_indexer()
    status = indexer.get_status()

    scanner = SecurityScanner()

    if request.diff:
        findings = scanner.scan_diff(request.diff)
        scope = "diff"
    elif status.repo_path and os.path.isdir(status.repo_path):
        findings = scanner.scan_repo(status.repo_path)
        scope = "repository"
    else:
        raise HTTPException(status_code=400, detail="No repo indexed and no diff provided")

    sec_summary = scanner.summarize(findings)

    # Optionally narrate with LLM
    context_str = ""
    try:
        if status.state == "done":
            retriever, _ = _get_retriever_and_graph()
            query = " ".join(f.title for f in findings[:3])
            chunks = retriever.retrieve(query or "security", top_k=5)
            context_str = retriever.format_context_for_prompt(chunks)
    except Exception:
        pass

    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    response_text = reasoner.security_analysis(
        [f.to_dict() for f in findings], context_str, scope
    )

    scorer = RiskScorer()
    risk = scorer.score(
        security_findings=len(findings),
        critical_security=sec_summary.get("has_critical", False),
    )

    elapsed_ms = (time.time() - start_time) * 1000

    input_data = {"scope": scope, "diff_provided": bool(request.diff)}
    output_data = {"response": response_text, "findings": sec_summary}
    record_id = _save_analysis(
        db, "security", input_data, output_data,
        risk_level=risk.level, risk_score=risk.score,
        response_time_ms=elapsed_ms
    )

    return AnalysisResponse(
        id=record_id,
        analysis_type="security",
        summary=f"Found {len(findings)} security issues across {scope}.",
        full_response=response_text,
        risk=risk.to_dict(),
        security_findings=[f.to_dict() for f in findings],
        llm_provider=get_active_provider_name(),
        is_fallback=is_fallback_active(),
        response_time_ms=elapsed_ms,
    )


@router.get("/impact/{function_name}")
def get_impact(function_name: str):
    """Get impact graph for a function."""
    indexer = get_indexer()
    graph = indexer.get_graph()
    if not graph:
        raise HTTPException(status_code=400, detail="Repository not indexed")
    impact = graph.get_impact(function_name, depth=3)
    return impact


@router.get("/graph")
def get_graph():
    """Get the full context graph (summarized)."""
    indexer = get_indexer()
    graph = indexer.get_graph()
    if not graph:
        raise HTTPException(status_code=400, detail="Repository not indexed")
    # Return a limited graph for visualization
    data = graph.to_dict()
    # Limit nodes/edges for frontend
    data["nodes"] = data["nodes"][:200]
    data["edges"] = data["edges"][:500]
    data["stats"] = graph.get_stats()
    return data


@router.post("/feedback")
def submit_feedback(request: FeedbackRequest, db: Session = Depends(get_db)):
    """Submit feedback on an analysis."""
    record = db.query(AnalysisRecord).filter(AnalysisRecord.id == request.analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")

    feedback = FeedbackRecord(
        analysis_id=request.analysis_id,
        rating=request.rating,
        comment=request.comment,
    )
    db.add(feedback)
    db.commit()
    return {"message": "Feedback recorded", "id": feedback.id}


@router.get("/history")
def get_history(
    skip: int = 0, limit: int = 50,
    analysis_type: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get analysis history."""
    query = db.query(AnalysisRecord)
    if analysis_type:
        query = query.filter(AnalysisRecord.analysis_type == analysis_type)
    if search:
        query = query.filter(AnalysisRecord.input_data.contains(search))
    total = query.count()
    records = query.order_by(AnalysisRecord.timestamp.desc()).offset(skip).limit(limit).all()
    return {
        "total": total,
        "items": [r.to_dict() for r in records],
        "skip": skip,
        "limit": limit,
    }


@router.get("/history/{analysis_id}")
def get_history_item(analysis_id: int, db: Session = Depends(get_db)):
    """Get a specific analysis by ID."""
    record = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return record.to_dict()


@router.get("/export/{analysis_id}", response_class=PlainTextResponse)
def export_analysis(analysis_id: int, db: Session = Depends(get_db)):
    """Export analysis as Markdown."""
    record = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")

    data = record.to_dict()
    output = data.get("output_data", {})
    response_text = output.get("response", str(output))
    risk = data.get("risk_level", "N/A")

    md = f"""# ContextCode AI Analysis Report

**Type:** {data['analysis_type']}
**Date:** {data['timestamp']}
**Risk Level:** {risk}
**LLM Provider:** {data['llm_provider']}
**Response Time:** {data['response_time_ms']:.0f}ms

---

## Input

```
{json.dumps(data.get('input_data', {}), indent=2)[:1000]}
```

---

## Analysis

{response_text}

---

## Evidence

- Citations: {data.get('citation_count', 0)} total, {data.get('valid_citation_count', 0)} verified
- Fallback mode: {data.get('is_fallback', False)}

---
*Generated by ContextCode AI*
"""
    return md


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics."""
    from sqlalchemy import func

    total_analyses = db.query(func.count(AnalysisRecord.id)).scalar()
    thumbs_up = db.query(func.count(FeedbackRecord.id)).filter(FeedbackRecord.rating == 1).scalar()
    thumbs_down = db.query(func.count(FeedbackRecord.id)).filter(FeedbackRecord.rating == -1).scalar()
    avg_time = db.query(func.avg(AnalysisRecord.response_time_ms)).scalar()
    by_type = db.query(AnalysisRecord.analysis_type, func.count(AnalysisRecord.id))\
                 .group_by(AnalysisRecord.analysis_type).all()

    indexer = get_indexer()
    idx_status = indexer.get_status()

    return {
        "total_analyses": total_analyses,
        "thumbs_up": thumbs_up,
        "thumbs_down": thumbs_down,
        "avg_response_time_ms": round(avg_time or 0, 1),
        "by_type": {t: c for t, c in by_type},
        "index_stats": idx_status.to_dict(),
    }
