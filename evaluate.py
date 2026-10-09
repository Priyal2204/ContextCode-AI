"""
ContextCode AI — Evaluation Script
Runs the system against seeded demo bugs and measures:
  - Root-cause accuracy
  - Citation validity rate
  - Average response time
  - Comparison against no-context baseline
"""
import sys
import os
import json
import time
import re
from pathlib import Path
from typing import Dict, Any, List

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

os.environ.setdefault("LLM_PROVIDER", os.getenv("LLM_PROVIDER", "mock"))

from rich.console import Console
from rich.table import Table
from rich import box

console = Console()


# ── Test cases ───────────────────────────────────────────────────────────────

TEST_CASES = [
    {
        "id": "bug1_none",
        "name": "Bug 1: NoneType AttributeError",
        "type": "debug",
        "input": {
            "error_message": "AttributeError: 'NoneType' object has no attribute 'get'",
            "stack_trace": (
                "Traceback (most recent call last):\n"
                "  File \"app/api.py\", line 67, in handle_create_order\n"
                "    result = orders.process_order(user[\"id\"], items, discount_code)\n"
                "  File \"app/orders.py\", line 36, in process_order\n"
                "    username = user.get(\"username\")\n"
                "AttributeError: 'NoneType' object has no attribute 'get'"
            ),
        },
        "expected_keywords": ["get_user", "None", "orders.py", "auth.py"],
        "expected_files": ["orders.py", "auth.py"],
    },
    {
        "id": "bug2_discount",
        "name": "Bug 2: Discount logic wrong condition",
        "type": "debug",
        "input": {
            "error_message": (
                "Discount codes are accepted but order total never changes. "
                "SAVE20 (20%) on $100 still charges $108 instead of $86.40."
            ),
            "stack_trace": "",
        },
        "expected_keywords": ["discount", "condition", "payments.py", "apply_discount"],
        "expected_files": ["payments.py"],
    },
    {
        "id": "bug3_security",
        "name": "Bug 3: SQL injection + hardcoded secret",
        "type": "review",
        "input": {
            "diff": (
                "--- a/app/database.py\n+++ b/app/database.py\n"
                "@@ -45,3 +45,4 @@\n"
                "-    cursor.execute(\"SELECT * FROM users WHERE username = ?\", (username,))\n"
                "+    query = f\"SELECT * FROM users WHERE username = '{username}'\"\n"
                "+    cursor.execute(query)\n"
                "--- a/app/config.py\n+++ b/app/config.py\n"
                "@@ -3,2 +3,3 @@\n"
                "-SECRET_KEY = os.environ.get('SECRET_KEY', 'changeme')\n"
                "+SECRET_KEY = \"super-secret-key-do-not-use-in-prod-abc123\"\n"
                "+DEBUG = True\n"
            ),
        },
        "expected_keywords": ["SQL injection", "hardcoded", "SECRET_KEY", "database.py"],
        "expected_files": ["database.py", "config.py"],
    },
]


# ── Evaluation functions ──────────────────────────────────────────────────────

def run_with_context(test_case: Dict, demo_repo_path: str) -> Dict[str, Any]:
    """Run analysis WITH full repository context (main system)."""
    from backend.indexer.indexer import get_indexer
    from backend.parser_module.parser import CodeParser
    from backend.retriever.retriever import ContextRetriever
    from backend.reasoner.reasoner import Reasoner
    from backend.validator.validator import CitationValidator
    from backend.llm.provider import get_llm_provider
    from backend.config import CHROMA_DIR, EMBEDDING_MODEL, TOP_K_CHUNKS

    indexer = get_indexer()
    start = time.time()

    # Ensure indexed
    status = indexer.get_status()
    if status.state != "done":
        console.print("[yellow]Indexing demo repo for evaluation...[/yellow]")
        indexer.index_repository(demo_repo_path, background=False)

    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    retriever = ContextRetriever(
        chroma_dir=CHROMA_DIR,
        collection_name=indexer.get_collection_name(),
        embedding_model=EMBEDDING_MODEL,
        graph=indexer.get_graph(),
    )

    tc_type = test_case["type"]
    inp = test_case["input"]

    if tc_type == "debug":
        combined = f"{inp['error_message']}\n{inp.get('stack_trace', '')}"
        parser = CodeParser()
        trace_info = parser.parse_stack_trace(combined)
        chunks = retriever.retrieve_with_graph_context(combined, top_k=TOP_K_CHUNKS,
                                                        trace_frames=trace_info.get("frames", []))
        context = retriever.format_context_for_prompt(chunks)
        response = reasoner.debug(combined, context, trace_info.get("frames", []))
    else:
        chunks = retriever.retrieve(inp["diff"][:500], top_k=TOP_K_CHUNKS)
        context = retriever.format_context_for_prompt(chunks)
        response = reasoner.review_pr(inp["diff"], context)

    elapsed = (time.time() - start) * 1000

    validator = CitationValidator(
        repo_path=demo_repo_path,
        commits=indexer.get_commits(),
        modules=indexer.get_modules(),
    )
    citation_data = validator.validate_text(response)

    return {
        "response": response,
        "elapsed_ms": elapsed,
        "citations": citation_data,
        "has_context": True,
    }


def run_without_context(test_case: Dict) -> Dict[str, Any]:
    """Run analysis WITHOUT repo context (baseline — single file only)."""
    from backend.reasoner.reasoner import Reasoner
    from backend.llm.provider import get_llm_provider

    llm = get_llm_provider()
    reasoner = Reasoner(llm)
    start = time.time()

    inp = test_case["input"]
    if test_case["type"] == "debug":
        combined = f"{inp['error_message']}\n{inp.get('stack_trace', '')}"
        response = reasoner.debug(combined, "## No repository context available.\n")
    else:
        response = reasoner.review_pr(inp["diff"], "## No repository context available.\n")

    elapsed = (time.time() - start) * 1000
    return {"response": response, "elapsed_ms": elapsed, "has_context": False}


def score_response(response: str, test_case: Dict) -> Dict[str, Any]:
    """Score a response against expected keywords and files."""
    resp_lower = response.lower()
    keywords = test_case.get("expected_keywords", [])
    files = test_case.get("expected_files", [])

    keyword_hits = sum(1 for kw in keywords if kw.lower() in resp_lower)
    file_hits = sum(1 for f in files if f.lower() in resp_lower)

    keyword_score = keyword_hits / max(len(keywords), 1)
    file_score = file_hits / max(len(files), 1)
    combined = (keyword_score * 0.6 + file_score * 0.4)

    return {
        "keyword_score": round(keyword_score, 2),
        "file_score": round(file_score, 2),
        "combined": round(combined, 2),
        "keyword_hits": keyword_hits,
        "keyword_total": len(keywords),
        "file_hits": file_hits,
        "file_total": len(files),
    }


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    console.print("\n[bold cyan]ContextCode AI — Evaluation[/bold cyan]\n")

    demo_repo = str(Path(__file__).parent / "demo_repo")
    if not os.path.isdir(demo_repo):
        console.print(f"[red]Demo repo not found: {demo_repo}[/red]")
        sys.exit(1)

    results = []
    all_with_ctx = []
    all_without_ctx = []

    for tc in TEST_CASES:
        console.print(f"[bold]Running: {tc['name']}[/bold]")

        # With context
        try:
            with_ctx = run_with_context(tc, demo_repo)
            score_ctx = score_response(with_ctx["response"], tc)
            with_ctx["score"] = score_ctx
        except Exception as e:
            console.print(f"  [red]With-context failed: {e}[/red]")
            with_ctx = {"response": "", "elapsed_ms": 0, "citations": {}, "score": {"combined": 0}}

        # Without context (baseline)
        try:
            without_ctx = run_without_context(tc)
            score_base = score_response(without_ctx["response"], tc)
            without_ctx["score"] = score_base
        except Exception as e:
            console.print(f"  [red]Baseline failed: {e}[/red]")
            without_ctx = {"response": "", "elapsed_ms": 0, "score": {"combined": 0}}

        all_with_ctx.append(with_ctx)
        all_without_ctx.append(without_ctx)

        cit = with_ctx.get("citations", {})
        console.print(
            f"  Context: accuracy={score_ctx['combined']:.0%} | "
            f"citations={cit.get('valid', 0)}/{cit.get('total', 0)} valid | "
            f"time={with_ctx['elapsed_ms']:.0f}ms"
        )
        console.print(
            f"  Baseline: accuracy={score_base['combined']:.0%} | "
            f"time={without_ctx['elapsed_ms']:.0f}ms"
        )

        results.append({
            "test_id": tc["id"],
            "test_name": tc["name"],
            "with_context": {
                "accuracy": score_ctx["combined"],
                "keyword_score": score_ctx["keyword_score"],
                "file_score": score_ctx["file_score"],
                "citation_total": cit.get("total", 0),
                "citation_valid": cit.get("valid", 0),
                "citation_rate": round(cit.get("valid", 0) / max(cit.get("total", 1), 1), 2),
                "response_time_ms": round(with_ctx["elapsed_ms"], 1),
            },
            "baseline": {
                "accuracy": score_base["combined"],
                "response_time_ms": round(without_ctx["elapsed_ms"], 1),
            },
            "improvement": round(score_ctx["combined"] - score_base["combined"], 2),
        })

    # ── Summary table ──
    console.print("\n")
    table = Table(title="Evaluation Results", box=box.ROUNDED)
    table.add_column("Test", style="cyan", width=35)
    table.add_column("Context Accuracy", justify="center")
    table.add_column("Baseline Accuracy", justify="center")
    table.add_column("Improvement", justify="center")
    table.add_column("Citations Valid", justify="center")
    table.add_column("Avg Time (ms)", justify="center")

    for r in results:
        wc = r["with_context"]
        bl = r["baseline"]
        imp = r["improvement"]
        imp_str = f"[green]+{imp:.0%}[/green]" if imp > 0 else f"[red]{imp:.0%}[/red]"
        table.add_row(
            r["test_name"][:34],
            f"{wc['accuracy']:.0%}",
            f"{bl['accuracy']:.0%}",
            imp_str,
            f"{wc['citation_valid']}/{wc['citation_total']}",
            f"{wc['response_time_ms']:.0f}",
        )

    console.print(table)

    # Aggregate metrics
    avg_accuracy = sum(r["with_context"]["accuracy"] for r in results) / len(results)
    avg_baseline = sum(r["baseline"]["accuracy"] for r in results) / len(results)
    avg_time = sum(r["with_context"]["response_time_ms"] for r in results) / len(results)
    total_cit = sum(r["with_context"]["citation_total"] for r in results)
    valid_cit = sum(r["with_context"]["citation_valid"] for r in results)
    cit_rate = valid_cit / max(total_cit, 1)

    console.print(f"\n[bold]Aggregate Metrics:[/bold]")
    console.print(f"  Root-cause accuracy (with context): [green]{avg_accuracy:.0%}[/green]")
    console.print(f"  Root-cause accuracy (baseline):     [yellow]{avg_baseline:.0%}[/yellow]")
    console.print(f"  Context improvement:                [cyan]+{avg_accuracy - avg_baseline:.0%}[/cyan]")
    console.print(f"  Citation validity rate:             [green]{cit_rate:.0%}[/green] ({valid_cit}/{total_cit})")
    console.print(f"  Average response time:              {avg_time:.0f}ms")

    # Save results
    summary = {
        "aggregate": {
            "avg_accuracy_with_context": round(avg_accuracy, 3),
            "avg_accuracy_baseline": round(avg_baseline, 3),
            "improvement": round(avg_accuracy - avg_baseline, 3),
            "citation_validity_rate": round(cit_rate, 3),
            "avg_response_time_ms": round(avg_time, 1),
        },
        "test_cases": results,
    }

    out_path = Path(__file__).parent / "results.json"
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=2)
    console.print(f"\n[dim]Results saved to {out_path}[/dim]")

    return summary


if __name__ == "__main__":
    main()
