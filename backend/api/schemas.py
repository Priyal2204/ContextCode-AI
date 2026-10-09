"""Pydantic schemas for API request/response models."""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class IndexRequest(BaseModel):
    repo_path: Optional[str] = None
    github_url: Optional[str] = None


class DebugRequest(BaseModel):
    error_message: str = Field(..., min_length=1, max_length=10000)
    stack_trace: Optional[str] = None
    repo_path: Optional[str] = None


class ReviewRequest(BaseModel):
    diff: str = Field(..., min_length=1, max_length=50000)
    description: Optional[str] = None
    repo_path: Optional[str] = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    repo_path: Optional[str] = None


class SecurityScanRequest(BaseModel):
    repo_path: Optional[str] = None
    diff: Optional[str] = None  # scan a diff instead of whole repo


class FeedbackRequest(BaseModel):
    analysis_id: int
    rating: int = Field(..., ge=-1, le=1)
    comment: Optional[str] = Field(None, max_length=1000)


class AnalysisResponse(BaseModel):
    id: Optional[int] = None
    analysis_type: str
    summary: str
    full_response: str
    risk: Optional[Dict[str, Any]] = None
    citations: Optional[Dict[str, Any]] = None
    security_findings: Optional[List[Dict[str, Any]]] = None
    impacted_files: Optional[List[str]] = None
    llm_provider: Optional[str] = None
    is_fallback: bool = False
    response_time_ms: float = 0
    timestamp: Optional[str] = None


class IndexStatusResponse(BaseModel):
    state: str
    repo_path: str
    total_files: int
    processed_files: int
    total_functions: int
    total_classes: int
    total_commits: int
    total_chunks: int
    current_file: str
    error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    progress_pct: int


class HealthResponse(BaseModel):
    status: str
    llm_provider: str
    is_fallback: bool
    indexed_repo: Optional[str] = None
    index_state: str
