"""SQLAlchemy models for ContextCode AI."""
import json
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, Boolean
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class AnalysisRecord(Base):
    """Stores every analysis performed."""
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_type = Column(String(50), nullable=False)  # debug, review, ask, security
    repo_path = Column(String(500))
    input_data = Column(Text)   # JSON of input
    output_data = Column(Text)  # JSON of output
    risk_level = Column(String(20))
    risk_score = Column(Float)
    llm_provider = Column(String(50))
    response_time_ms = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    citation_count = Column(Integer, default=0)
    valid_citation_count = Column(Integer, default=0)
    is_fallback = Column(Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "analysis_type": self.analysis_type,
            "repo_path": self.repo_path,
            "input_data": json.loads(self.input_data) if self.input_data else {},
            "output_data": json.loads(self.output_data) if self.output_data else {},
            "risk_level": self.risk_level,
            "risk_score": self.risk_score,
            "llm_provider": self.llm_provider,
            "response_time_ms": self.response_time_ms,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "citation_count": self.citation_count,
            "valid_citation_count": self.valid_citation_count,
            "is_fallback": self.is_fallback,
        }


class FeedbackRecord(Base):
    """Stores user feedback on analyses."""
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, nullable=False)
    rating = Column(Integer)  # 1 = thumbs up, -1 = thumbs down
    comment = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "analysis_id": self.analysis_id,
            "rating": self.rating,
            "comment": self.comment,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


class EvaluationResult(Base):
    """Stores evaluation run results."""
    __tablename__ = "evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_at = Column(DateTime, default=datetime.utcnow)
    results_json = Column(Text)

    def to_dict(self):
        return {
            "id": self.id,
            "run_at": self.run_at.isoformat() if self.run_at else None,
            "results": json.loads(self.results_json) if self.results_json else {},
        }
