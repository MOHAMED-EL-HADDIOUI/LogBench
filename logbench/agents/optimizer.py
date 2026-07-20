"""Coverage optimizer — identifies gaps and recommends evaluation expansion."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, Judgment, Trace

logger = logging.getLogger(__name__)


class CoverageOptimizer:
    """Find gaps in evaluation coverage and recommend improvements."""

    def __init__(self, config: Any = None) -> None:
        self.config = config

    def find_gaps(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
    ) -> list[dict[str, Any]]:
        """Identify coverage gaps across multiple dimensions."""
        gaps = []

        # Difficulty coverage
        difficulty_counts: dict[str, int] = {}
        for j in judgments:
            difficulty_counts[j.difficulty] = difficulty_counts.get(j.difficulty, 0) + 1

        for difficulty in ["easy", "medium", "hard", "expert"]:
            if difficulty_counts.get(difficulty, 0) < 3:
                gaps.append({
                    "type": "difficulty_gap",
                    "dimension": "difficulty",
                    "missing": difficulty,
                    "current_count": difficulty_counts.get(difficulty, 0),
                    "recommended_minimum": 5,
                    "priority": "HIGH" if difficulty in ("hard", "expert") else "MEDIUM",
                    "recommendation": f"Add more {difficulty} difficulty evaluation cases",
                })

        # Intent coverage
        intent_cluster_count: dict[str, int] = {}
        for j in judgments:
            intent_cluster_count[j.label] = intent_cluster_count.get(j.label, 0) + 1

        low_coverage_intents = [
            intent for intent, count in intent_cluster_count.items() if count < 3
        ]
        if low_coverage_intents:
            gaps.append({
                "type": "intent_gap",
                "dimension": "intent",
                "missing": low_coverage_intents,
                "priority": "MEDIUM",
                "recommendation": f"Expand coverage for intents: {', '.join(low_coverage_intents[:5])}",
            })

        # Edge case coverage
        edge_clusters = [c for c in clusters if c.is_edge_case]
        for edge_type in ["small_cluster", "negative_feedback", "high_latency",
                          "tool_failure", "hallucination", "outlier"]:
            type_count = sum(
                1 for c in edge_clusters
                if edge_type in [t if isinstance(t, str) else t.value for t in c.edge_case_types]
            )
            if type_count == 0:
                gaps.append({
                    "type": "edge_case_gap",
                    "dimension": "edge_case",
                    "missing": edge_type,
                    "priority": "HIGH" if edge_type in ("hallucination", "safety") else "MEDIUM",
                    "recommendation": f"No evaluation cases for edge type: {edge_type}",
                })

        # Quality coverage
        low_quality = [j for j in judgments if j.quality <= 4]
        if len(low_quality) > len(judgments) * 0.2:
            gaps.append({
                "type": "quality_gap",
                "dimension": "quality",
                "missing": "low_quality_cases",
                "current_count": len(low_quality),
                "priority": "HIGH",
                "recommendation": f"{len(low_quality)} clusters have quality ≤ 4 — investigate and add targeted evaluations",
            })

        # Trace volume coverage
        small_clusters = [c for c in clusters if c.size < 5]
        if len(small_clusters) > len(clusters) * 0.3:
            gaps.append({
                "type": "volume_gap",
                "dimension": "trace_volume",
                "missing": "sufficient_traces",
                "current_count": len(small_clusters),
                "priority": "MEDIUM",
                "recommendation": f"{len(small_clusters)} clusters have < 5 traces — collect more data for these intents",
            })

        logger.info("Found %d coverage gaps", len(gaps))
        return gaps

    def compute_coverage_score(
        self, clusters: list[Cluster], judgments: list[Judgment]
    ) -> dict[str, Any]:
        """Compute overall coverage score across dimensions."""
        dimensions = {}

        # Difficulty coverage
        difficulties = {j.difficulty for j in judgments}
        dimensions["difficulty"] = len(difficulties) / 4  # 4 difficulty levels

        # Intent diversity
        intents = {j.label for j in judgments}
        dimensions["intent_diversity"] = min(1.0, len(intents) / 10)  # target 10 intents

        # Edge case coverage
        edge_types = set()
        for c in clusters:
            for t in c.edge_case_types:
                edge_types.add(t.value if hasattr(t, "value") else str(t))
        dimensions["edge_case_coverage"] = min(1.0, len(edge_types) / 9)  # 9 edge types

        # Quality balance
        if judgments:
            qualities = [j.quality for j in judgments]
            avg = sum(qualities) / len(qualities)
            dimensions["quality_balance"] = min(1.0, avg / 8)  # target avg 8

        overall = sum(dimensions.values()) / max(len(dimensions), 1)

        return {
            "overall": round(overall, 3),
            "dimensions": {k: round(v, 3) for k, v in dimensions.items()},
            "grade": "A" if overall > 0.8 else "B" if overall > 0.6 else "C" if overall > 0.4 else "D",
        }
