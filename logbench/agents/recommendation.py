"""Recommendation engine — generates actionable improvement recommendations."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, Judgment

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """Generate prioritized recommendations from analysis results."""

    def __init__(self, config: Any = None) -> None:
        self.config = config

    def generate(
        self,
        analysis: dict[str, Any],
        regression_issues: list[dict[str, Any]],
        coverage_gaps: list[dict[str, Any]],
        clusters: list[Cluster],
        judgments: list[Judgment],
    ) -> list[dict[str, Any]]:
        """Generate prioritized recommendations."""
        recommendations = []

        # From regressions
        for issue in regression_issues:
            recommendations.append({
                "category": "regression",
                "priority": issue["severity"],
                "title": f"Regression: {issue['type']}",
                "description": issue["summary"],
                "action": self._recommend_for_regression(issue),
                "impact": "HIGH" if issue["severity"] == "HIGH" else "MEDIUM",
            })

        # From coverage gaps
        for gap in coverage_gaps:
            recommendations.append({
                "category": "coverage",
                "priority": gap["priority"],
                "title": f"Coverage gap: {gap['dimension']}",
                "description": gap["recommendation"],
                "action": gap["recommendation"],
                "impact": "MEDIUM",
            })

        # From quality analysis
        summary = analysis.get("summary", {})
        if summary.get("hallucination_rate", 0) > 0.05:
            recommendations.append({
                "category": "quality",
                "priority": "HIGH",
                "title": "High hallucination rate detected",
                "description": f"Hallucination rate is {summary['hallucination_rate']:.1%}",
                "action": "Review hallucination-prone clusters and add grounding evaluations",
                "impact": "HIGH",
            })

        quality_outliers = summary.get("quality_outliers", [])
        if quality_outliers:
            recommendations.append({
                "category": "quality",
                "priority": "MEDIUM",
                "title": f"{len(quality_outliers)} low-quality clusters detected",
                "description": "Clusters with quality ≤ 3 need attention",
                "action": f"Investigate clusters: {[o['cluster_id'] for o in quality_outliers[:5]]}",
                "impact": "MEDIUM",
            })

        # From safety
        safety_count = summary.get("safety_issues", 0)
        if safety_count > 0:
            recommendations.append({
                "category": "safety",
                "priority": "CRITICAL",
                "title": f"{safety_count} safety concerns detected",
                "description": "Some responses have safety issues",
                "action": "Review safety-flagged clusters immediately",
                "impact": "CRITICAL",
            })

        # Sort by priority
        priority_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        recommendations.sort(key=lambda r: priority_order.get(r["priority"], 99))

        logger.info("Generated %d recommendations", len(recommendations))
        return recommendations

    def _recommend_for_regression(self, issue: dict[str, Any]) -> str:
        """Generate specific recommendation for a regression issue."""
        if issue["type"] == "hallucination_regression":
            return (
                "Investigate clusters with increased hallucination. "
                "Consider adding retrieval-augmented generation or grounding constraints."
            )
        elif issue["type"] == "accuracy_regression":
            return (
                "Run per-intent accuracy analysis to identify failing categories. "
                "Consider fine-tuning or prompt engineering for affected intents."
            )
        elif issue["type"] == "latency_regression":
            return (
                "Profile latency-heavy requests. "
                "Consider model optimization, caching, or batching."
            )
        return "Investigate the regression and apply targeted fixes."
