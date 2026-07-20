"""Result analyzer — identifies patterns, regressions, and anomalies in evaluation data."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, Judgment, RegressionResult, Trace

logger = logging.getLogger(__name__)


class ResultAnalyzer:
    """Analyze evaluation results for patterns, regressions, and anomalies."""

    def __init__(self, config: Any = None) -> None:
        self.config = config

    def analyze(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
    ) -> dict[str, Any]:
        """Comprehensive analysis of current evaluation state."""

        # Quality distribution
        qualities = [j.quality for j in judgments]
        avg_quality = sum(qualities) / max(len(qualities), 1)

        # Hallucination analysis
        hallucinations = [j for j in judgments if j.hallucination]
        hallucination_rate = len(hallucinations) / max(len(judgments), 1)

        # Edge case analysis
        edge_clusters = [c for c in clusters if c.is_edge_case]
        edge_trace_count = sum(c.size for c in edge_clusters)

        # Failure mode distribution
        failure_modes: dict[str, int] = {}
        for j in judgments:
            if j.failure_mode and j.failure_mode != "none":
                failure_modes[j.failure_mode] = failure_modes.get(j.failure_mode, 0) + 1

        # Difficulty distribution
        difficulty_dist: dict[str, int] = {}
        for j in judgments:
            difficulty_dist[j.difficulty] = difficulty_dist.get(j.difficulty, 0) + 1

        # Intent clustering
        intents: dict[str, int] = {}
        for j in judgments:
            intents[j.label] = intents.get(j.label, 0) + 1

        # Quality outliers (very low quality clusters)
        quality_outliers = [
            {"cluster_id": j.cluster_id, "label": j.label, "quality": j.quality}
            for j in judgments
            if j.quality <= 3
        ]

        # Safety concerns
        safety_issues = [j for j in judgments if j.safety_concern]

        summary = {
            "total_clusters": len(clusters),
            "total_traces": sum(c.size for c in clusters),
            "avg_quality": round(avg_quality, 2),
            "hallucination_rate": round(hallucination_rate, 4),
            "edge_cases": len(edge_clusters),
            "edge_traces": edge_trace_count,
            "failure_modes": failure_modes,
            "difficulty_distribution": difficulty_dist,
            "top_intents": dict(sorted(intents.items(), key=lambda x: x[1], reverse=True)[:10]),
            "quality_outliers": quality_outliers,
            "safety_issues": len(safety_issues),
        }

        return {"summary": summary, "avg_quality": avg_quality, "hallucination_rate": hallucination_rate}

    def detect_regression_issues(
        self, regressions: list[RegressionResult]
    ) -> list[dict[str, Any]]:
        """Detect and categorize regression issues."""
        issues = []
        for reg in regressions:
            for metric, delta in reg.deltas.items():
                if metric == "hallucination_rate" and delta > 0.02:
                    issues.append({
                        "type": "hallucination_regression",
                        "severity": "HIGH" if delta > 0.1 else "MEDIUM",
                        "metric": metric,
                        "delta": delta,
                        "model_a": reg.model_a.model_name,
                        "model_b": reg.model_b.model_name,
                        "summary": f"Hallucination rate increased by {delta:.1%} "
                                   f"({reg.model_a.model_name} → {reg.model_b.model_name})",
                    })
                elif metric == "accuracy" and delta < -0.05:
                    issues.append({
                        "type": "accuracy_regression",
                        "severity": "HIGH" if delta < -0.15 else "MEDIUM",
                        "metric": metric,
                        "delta": delta,
                        "model_a": reg.model_a.model_name,
                        "model_b": reg.model_b.model_name,
                        "summary": f"Accuracy decreased by {abs(delta):.1%} "
                                   f"({reg.model_a.model_name} → {reg.model_b.model_name})",
                    })
                elif metric == "latency" and delta > 0.2:
                    issues.append({
                        "type": "latency_regression",
                        "severity": "MEDIUM",
                        "metric": metric,
                        "delta": delta,
                        "model_a": reg.model_a.model_name,
                        "model_b": reg.model_b.model_name,
                        "summary": f"Latency increased by {delta:.0%}",
                    })
        return issues

    def analyze_regression(self, regression: RegressionResult) -> dict[str, Any]:
        """Deep-dive analysis of a single regression."""
        issues = self.detect_regression_issues([regression])
        causes = []

        for issue in issues:
            if issue["type"] == "hallucination_regression":
                causes.append({
                    "cause": "Model may be overconfident on uncertain topics",
                    "evidence": f"Hallucination +{issue['delta']:.1%}",
                    "suggested_fix": "Add more grounding examples to evaluation set",
                })
            elif issue["type"] == "accuracy_regression":
                causes.append({
                    "cause": "Model may struggle with specific intent types",
                    "evidence": f"Accuracy {issue['delta']:.1%}",
                    "suggested_fix": "Run cluster-level analysis to identify failing intents",
                })

        return {
            "regression": regression.summary,
            "issues": issues,
            "causes": causes,
            "recommended_actions": [
                c["suggested_fix"] for c in causes
            ],
        }
