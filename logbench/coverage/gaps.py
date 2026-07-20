"""Gap detector — identifies missing evaluation coverage areas."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, Judgment, Trace

logger = logging.getLogger(__name__)


class GapDetector:
    """Detect gaps in evaluation coverage."""

    REQUIRED_EDGE_TYPES = {
        "small_cluster", "negative_feedback", "high_latency",
        "tool_failure", "hallucination", "outlier",
        "long_prompt", "short_prompt", "rare_intent",
    }

    REQUIRED_DIFFICULTIES = {"easy", "medium", "hard", "expert"}

    def detect(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
    ) -> list[dict[str, Any]]:
        """Detect all coverage gaps."""
        gaps = []

        # Edge type gaps
        covered_types = set()
        for c in clusters:
            for t in c.edge_case_types:
                covered_types.add(t.value if hasattr(t, "value") else str(t))

        missing_edge_types = self.REQUIRED_EDGE_TYPES - covered_types
        for et in missing_edge_types:
            gaps.append({
                "type": "missing_edge_case_type",
                "severity": "HIGH" if et in ("hallucination", "safety") else "MEDIUM",
                "description": f"No evaluation for edge case type: {et}",
                "recommendation": f"Generate synthetic cases for '{et}' scenarios",
            })

        # Difficulty gaps
        covered_difficulties = {j.difficulty for j in judgments}
        missing_difficulties = self.REQUIRED_DIFFICULTIES - covered_difficulties
        for d in missing_difficulties:
            gaps.append({
                "type": "missing_difficulty",
                "severity": "HIGH" if d in ("hard", "expert") else "MEDIUM",
                "description": f"No evaluation for difficulty level: {d}",
                "recommendation": f"Create {d}-difficulty test cases",
            })

        # Intent coverage gaps
        intent_counts: dict[str, int] = {}
        for j in judgments:
            intent_counts[j.label] = intent_counts.get(j.label, 0) + 1

        for intent, count in intent_counts.items():
            if count < 3:
                gaps.append({
                    "type": "thin_intent_coverage",
                    "severity": "MEDIUM",
                    "description": f"Intent '{intent}' has only {count} evaluation cases",
                    "recommendation": f"Expand evaluation coverage for intent '{intent}'",
                })

        # Low quality gaps
        low_quality = [j for j in judgments if j.quality <= 4]
        if low_quality:
            gaps.append({
                "type": "low_quality_clusters",
                "severity": "HIGH",
                "description": f"{len(low_quality)} clusters have quality ≤ 4",
                "recommendation": "Investigate low-quality clusters and improve responses",
            })

        # Trace volume gaps
        small_clusters = [c for c in clusters if c.size < 3]
        if small_clusters:
            gaps.append({
                "type": "insufficient_traces",
                "severity": "LOW",
                "description": f"{len(small_clusters)} clusters have < 3 traces",
                "recommendation": "Collect more production data for these intent clusters",
            })

        # Language gap (heuristic)
        non_english_hints = sum(
            1 for t in traces
            if any(ord(c) > 0x024F for c in t.user_query[:100])
        )
        if non_english_hints == 0 and len(traces) > 100:
            gaps.append({
                "type": "language_gap",
                "severity": "MEDIUM",
                "description": "No non-English queries detected in production traces",
                "recommendation": "Consider adding multilingual evaluation cases",
            })

        # Long context gap
        long_queries = [t for t in traces if len(t.user_query.split()) > 200]
        if not long_queries and len(traces) > 50:
            gaps.append({
                "type": "long_context_gap",
                "severity": "LOW",
                "description": "No long-context queries detected",
                "recommendation": "Add long-context evaluation scenarios",
            })

        logger.info("Detected %d coverage gaps", len(gaps))
        return gaps
