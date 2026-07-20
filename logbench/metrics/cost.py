"""Cost tracking and token analytics."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

# Pricing per 1M tokens (USD) — as of 2026
MODEL_PRICING: dict[str, dict[str, float]] = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-5": {"input": 5.00, "output": 15.00},
    "claude-3.5-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
    "deepseek-chat": {"input": 0.14, "output": 0.28},
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.00},
}


class CostTracker:
    """Track API costs per model with token-level granularity."""

    def __init__(self) -> None:
        self._records: list[dict[str, Any]] = []

    def record(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float = 0,
        trace_id: str = "",
    ) -> dict[str, Any]:
        """Record a single API call's cost."""
        pricing = MODEL_PRICING.get(model, {"input": 0.0, "output": 0.0})
        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        total_cost = input_cost + output_cost

        record = {
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "input_cost": round(input_cost, 6),
            "output_cost": round(output_cost, 6),
            "total_cost": round(total_cost, 6),
            "latency_ms": latency_ms,
            "trace_id": trace_id,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        self._records.append(record)
        return record

    def get_summary(self, model: str | None = None) -> dict[str, Any]:
        """Get cost summary, optionally filtered by model."""
        records = self._records
        if model:
            records = [r for r in records if r["model"] == model]

        if not records:
            return {"total_cost": 0, "total_tokens": 0, "requests": 0}

        total_input = sum(r["input_tokens"] for r in records)
        total_output = sum(r["output_tokens"] for r in records)
        total_cost = sum(r["total_cost"] for r in records)
        avg_latency = sum(r["latency_ms"] for r in records) / len(records)

        return {
            "requests": len(records),
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "total_tokens": total_input + total_output,
            "total_cost": round(total_cost, 4),
            "avg_latency_ms": round(avg_latency, 1),
            "cost_per_request": round(total_cost / len(records), 6),
        }

    def get_model_breakdown(self) -> dict[str, dict[str, Any]]:
        """Get cost breakdown by model."""
        models: dict[str, list] = {}
        for r in self._records:
            models.setdefault(r["model"], []).append(r)

        return {model: self.get_summary(model) for model in models}

    def format_weekly_report(self) -> str:
        """Format a weekly cost report."""
        breakdown = self.get_model_breakdown()
        overall = self.get_summary()

        lines = [
            "# Weekly AI Cost Report",
            "",
            f"**Total Cost:** ${overall['total_cost']:.2f}",
            f"**Total Requests:** {overall['requests']:,}",
            f"**Total Tokens:** {overall['total_tokens']:,}",
            f"**Avg Latency:** {overall['avg_latency_ms']:.0f}ms",
            "",
            "## Per-Model Breakdown",
            "",
            "| Model | Requests | Tokens | Cost |",
            "|-------|----------|--------|------|",
        ]

        for model, stats in sorted(breakdown.items(), key=lambda x: x[1]["total_cost"], reverse=True):
            lines.append(
                f"| {model} | {stats['requests']:,} | {stats['total_tokens']:,} | ${stats['total_cost']:.4f} |"
            )

        return "\n".join(lines)
