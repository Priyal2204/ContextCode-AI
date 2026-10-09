"""Unit tests for the risk scorer."""
import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.risk.scorer import RiskScorer, RiskResult


@pytest.fixture
def scorer():
    return RiskScorer()


def test_low_risk(scorer):
    result = scorer.score(
        affected_functions=1,
        has_test_coverage=True,
        lines_changed=5,
        security_findings=0,
    )
    assert result.level == "LOW"
    assert 0.0 <= result.score <= 0.3


def test_medium_risk_no_tests(scorer):
    result = scorer.score(
        affected_functions=3,
        has_test_coverage=False,
        lines_changed=30,
        security_findings=0,
    )
    assert result.level in ("MEDIUM", "HIGH")
    assert result.score >= 0.3


def test_high_risk_critical_security(scorer):
    result = scorer.score(
        affected_functions=5,
        has_test_coverage=False,
        lines_changed=100,
        security_findings=2,
        critical_security=True,
    )
    assert result.level == "HIGH"
    assert result.score >= 0.6


def test_result_has_explanation(scorer):
    result = scorer.score(affected_functions=2, lines_changed=10)
    assert isinstance(result.explanation, str)
    assert len(result.explanation) > 10


def test_result_has_factors(scorer):
    result = scorer.score(affected_functions=2, security_findings=1)
    assert len(result.factors) > 0
    for f in result.factors:
        assert "name" in f
        assert "contribution" in f


def test_to_dict(scorer):
    result = scorer.score()
    d = result.to_dict()
    assert "level" in d
    assert "score" in d
    assert "explanation" in d
    assert "factors" in d


def test_score_capped_at_one(scorer):
    result = scorer.score(
        affected_functions=100,
        has_test_coverage=False,
        lines_changed=10000,
        security_findings=10,
        critical_security=True,
    )
    assert result.score <= 1.0
