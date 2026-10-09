"""Risk scorer: computes Low/Medium/High risk from multiple signals."""
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class RiskResult:
    """Result of risk scoring."""
    level: str          # LOW, MEDIUM, HIGH
    score: float        # 0.0 - 1.0
    explanation: str
    factors: List[Dict[str, Any]]

    def to_dict(self):
        return {
            "level": self.level,
            "score": round(self.score, 2),
            "explanation": self.explanation,
            "factors": self.factors,
        }


class RiskScorer:
    """Computes risk based on impact, test coverage, change size, and security."""

    def score(
        self,
        affected_functions: int = 0,
        has_test_coverage: bool = True,
        lines_changed: int = 0,
        security_findings: int = 0,
        critical_security: bool = False,
        touched_files: int = 0,
        graph_depth: int = 0,
    ) -> RiskResult:
        """Compute risk score and level."""
        factors = []
        score = 0.0

        # Factor 1: Affected functions / impact spread
        if affected_functions >= 10:
            score += 0.35
            factors.append({"name": "Impact spread", "value": affected_functions, "contribution": "high",
                             "note": f"{affected_functions} dependent functions affected"})
        elif affected_functions >= 3:
            score += 0.20
            factors.append({"name": "Impact spread", "value": affected_functions, "contribution": "medium",
                             "note": f"{affected_functions} dependent functions affected"})
        else:
            score += 0.05
            factors.append({"name": "Impact spread", "value": affected_functions, "contribution": "low",
                             "note": f"{affected_functions} dependent functions affected"})

        # Factor 2: Test coverage
        if not has_test_coverage:
            score += 0.30
            factors.append({"name": "Test coverage", "value": "none", "contribution": "high",
                             "note": "No tests found for affected code"})
        else:
            factors.append({"name": "Test coverage", "value": "present", "contribution": "low",
                             "note": "Tests exist for affected code"})

        # Factor 3: Change size
        if lines_changed >= 200:
            score += 0.20
            factors.append({"name": "Change size", "value": lines_changed, "contribution": "high",
                             "note": f"Large change: {lines_changed} lines"})
        elif lines_changed >= 50:
            score += 0.12
            factors.append({"name": "Change size", "value": lines_changed, "contribution": "medium",
                             "note": f"Medium change: {lines_changed} lines"})
        else:
            score += 0.03
            factors.append({"name": "Change size", "value": lines_changed, "contribution": "low",
                             "note": f"Small change: {lines_changed} lines"})

        # Factor 4: Security findings
        if critical_security:
            score += 0.40
            factors.append({"name": "Security", "value": "critical", "contribution": "critical",
                             "note": f"{security_findings} security issues including critical ones"})
        elif security_findings > 0:
            score += 0.15 * min(security_findings, 3)
            factors.append({"name": "Security", "value": security_findings, "contribution": "medium",
                             "note": f"{security_findings} security findings"})
        else:
            factors.append({"name": "Security", "value": 0, "contribution": "none",
                             "note": "No security issues found"})

        # Factor 5: Graph depth (propagation potential)
        if graph_depth >= 3:
            score += 0.10
            factors.append({"name": "Call depth", "value": graph_depth, "contribution": "medium",
                             "note": f"Changes propagate {graph_depth} levels deep"})

        # Normalize
        score = min(score, 1.0)

        # Determine level
        if score >= 0.6 or critical_security:
            level = "HIGH"
        elif score >= 0.3:
            level = "MEDIUM"
        else:
            level = "LOW"

        explanation = self._build_explanation(level, factors, score)

        return RiskResult(level=level, score=score, explanation=explanation, factors=factors)

    def score_from_pr_analysis(self, analysis: Dict[str, Any]) -> RiskResult:
        """Score from a PR analysis result dict."""
        return self.score(
            affected_functions=len(analysis.get("impacted_functions", [])),
            has_test_coverage=analysis.get("has_test_coverage", True),
            lines_changed=analysis.get("lines_changed", 0),
            security_findings=len(analysis.get("security_findings", [])),
            critical_security=any(
                f.get("severity") == "CRITICAL"
                for f in analysis.get("security_findings", [])
            ),
            touched_files=len(analysis.get("touched_files", [])),
        )

    def _build_explanation(self, level: str, factors: List[Dict], score: float) -> str:
        high_factors = [f for f in factors if f["contribution"] in ("high", "critical")]
        medium_factors = [f for f in factors if f["contribution"] == "medium"]

        parts = [f"Risk level {level} (score: {score:.0%})."]
        if high_factors:
            parts.append("Key concerns: " + "; ".join(f["note"] for f in high_factors) + ".")
        if medium_factors:
            parts.append("Also: " + "; ".join(f["note"] for f in medium_factors) + ".")
        return " ".join(parts)
