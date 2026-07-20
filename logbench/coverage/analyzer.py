"""Coverage analyzer — tracks and visualizes evaluation coverage across dimensions."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, EvalDataset, Judgment, Trace

logger = logging.getLogger(__name__)


class CoverageAnalyzer:
    """Multi-dimensional evaluation coverage analysis."""

    DIMENSIONS = ["intent", "difficulty", "edge_case", "domain", "language", "failure_mode"]

    def __init__(self) -> None:
        self._history: list[dict[str, Any]] = []

    def analyze(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
        dataset: EvalDataset | None = None,
    ) -> dict[str, Any]:
        """Compute comprehensive coverage analysis."""

        # Intent coverage
        intents = {j.label: 0 for j in judgments}
        for j in judgments:
            intents[j.label] = intents.get(j.label, 0) + 1

        # Difficulty coverage
        difficulties = {"easy": 0, "medium": 0, "hard": 0, "expert": 0}
        for j in judgments:
            difficulties[j.difficulty] = difficulties.get(j.difficulty, 0) + 1

        # Edge case type coverage
        edge_types: dict[str, int] = {}
        for c in clusters:
            for et in c.edge_case_types:
                name = et.value if hasattr(et, "value") else str(et)
                edge_types[name] = edge_types.get(name, 0) + 1

        # Failure mode coverage
        failure_modes: dict[str, int] = {}
        for j in judgments:
            if j.failure_mode and j.failure_mode != "none":
                failure_modes[j.failure_mode] = failure_modes.get(j.failure_mode, 0) + 1

        # Domain analysis
        domains = self._extract_domains(traces)

        # Compute scores per dimension
        scores = {}
        scores["intent"] = min(1.0, len(intents) / 15)
        scores["difficulty"] = sum(1 for v in difficulties.values() if v > 0) / 4
        scores["edge_case"] = min(1.0, len(edge_types) / 9)
        scores["failure_mode"] = min(1.0, len(failure_modes) / 6)
        scores["domain"] = min(1.0, len(domains) / 10)

        overall = sum(scores.values()) / max(len(scores), 1)

        result = {
            "overall_score": round(overall, 3),
            "grade": self._score_to_grade(overall),
            "dimensions": {k: round(v, 3) for k, v in scores.items()},
            "intent_distribution": intents,
            "difficulty_distribution": difficulties,
            "edge_case_types": edge_types,
            "failure_modes": failure_modes,
            "domains": domains,
            "total_traces": len(traces),
            "total_clusters": len(clusters),
            "total_judgments": len(judgments),
        }

        self._history.append({
            "overall": overall,
            "dimensions": scores.copy(),
        })

        return result

    def format_heatmap(self, analysis: dict[str, Any]) -> str:
        """Format coverage as a text heatmap."""
        lines = ["Evaluation Coverage Report", "=" * 50, ""]

        dimensions = analysis["dimensions"]
        for dim, score in sorted(dimensions.items(), key=lambda x: x[1]):
            bar_len = int(score * 20)
            bar = "█" * bar_len + "░" * (20 - bar_len)
            pct = score * 100
            lines.append(f"{dim:<18} {bar} {pct:.0f}%")

        lines.extend([
            "",
            f"Overall: {analysis['grade']} ({analysis['overall_score']:.1%})",
            "",
            "Intent Distribution:",
        ])
        for intent, count in sorted(analysis["intent_distribution"].items(), key=lambda x: x[1], reverse=True)[:10]:
            lines.append(f"  {intent}: {count}")

        return "\n".join(lines)

    def trend(self) -> dict[str, Any]:
        """Get coverage trend over time."""
        if len(self._history) < 2:
            return {"trend": "insufficient_data", "changes": {}}

        latest = self._history[-1]["dimensions"]
        previous = self._history[-2]["dimensions"]

        changes = {}
        for dim in latest:
            delta = latest[dim] - previous.get(dim, 0)
            changes[dim] = round(delta, 3)

        improving = sum(1 for v in changes.values() if v > 0)
        declining = sum(1 for v in changes.values() if v < 0)

        return {
            "trend": "improving" if improving > declining else "declining" if declining > improving else "stable",
            "changes": changes,
            "history_length": len(self._history),
        }

    def _extract_domains(self, traces: list[Trace]) -> dict[str, int]:
        """Extract domain categories from traces."""
        domain_keywords = {
            "authentication": ["login", "password", "auth", "account", "sign"],
            "billing": ["payment", "charge", "refund", "invoice", "subscription"],
            "technical": ["error", "bug", "crash", "api", "code", "debug"],
            "onboarding": ["setup", "install", "configure", "getting started"],
            "support": ["help", "issue", "problem", "stuck", "broken"],
            "developer": ["api", "sdk", "integration", "webhook", "endpoint"],
            "security": ["security", "encrypt", "ssl", "vulnerability"],
            "data": ["database", "query", "backup", "export", "import"],
        }

        domains: dict[str, int] = {}
        for trace in traces:
            query_lower = trace.user_query.lower()
            for domain, keywords in domain_keywords.items():
                if any(kw in query_lower for kw in keywords):
                    domains[domain] = domains.get(domain, 0) + 1

        return domains

    def _score_to_grade(self, score: float) -> str:
        if score > 0.85:
            return "A"
        elif score > 0.7:
            return "B"
        elif score > 0.5:
            return "C"
        elif score > 0.3:
            return "D"
        return "F"
