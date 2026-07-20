"""Trend analysis for quality metrics over time."""

from __future__ import annotations

import statistics
from typing import Any


class TrendAnalyzer:
    """Analyze trends in quality metrics over time."""

    def __init__(self) -> None:
        self._data_points: list[dict[str, Any]] = []

    def add_data_point(self, timestamp: str, metrics: dict[str, float]) -> None:
        self._data_points.append({"timestamp": timestamp, "metrics": metrics})

    def analyze(self, metric: str, window: int = 7) -> dict[str, Any]:
        """Analyze trend for a specific metric."""
        values = [
            dp["metrics"].get(metric, 0)
            for dp in self._data_points
            if metric in dp.get("metrics", {})
        ]

        if len(values) < 3:
            return {"trend": "insufficient_data", "data_points": len(values)}

        # Recent window
        recent = values[-window:] if len(values) >= window else values
        older = values[:len(values) - window] if len(values) > window else values[:1]

        recent_avg = statistics.mean(recent)
        older_avg = statistics.mean(older)

        # Direction
        delta = recent_avg - older_avg
        pct_change = (delta / max(abs(older_avg), 0.001)) * 100

        if abs(pct_change) < 1:
            direction = "stable"
        elif pct_change > 0:
            direction = "improving"
        else:
            direction = "declining"

        # Volatility
        volatility = statistics.stdev(values) if len(values) > 1 else 0

        # Simple linear regression slope
        n = len(values)
        x_mean = (n - 1) / 2
        y_mean = statistics.mean(values)
        numerator = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
        denominator = sum((i - x_mean) ** 2 for i in range(n))
        slope = numerator / max(denominator, 1)

        return {
            "metric": metric,
            "direction": direction,
            "recent_avg": round(recent_avg, 4),
            "older_avg": round(older_avg, 4),
            "delta": round(delta, 4),
            "pct_change": round(pct_change, 2),
            "slope": round(slope, 6),
            "volatility": round(volatility, 4),
            "data_points": len(values),
        }

    def analyze_all(self, window: int = 7) -> dict[str, dict[str, Any]]:
        """Analyze trends for all tracked metrics."""
        all_metrics = set()
        for dp in self._data_points:
            all_metrics.update(dp.get("metrics", {}).keys())

        return {metric: self.analyze(metric, window) for metric in all_metrics}

    def get_summary(self) -> dict[str, Any]:
        """Get overall trend summary."""
        trends = self.analyze_all()
        improving = sum(1 for t in trends.values() if t.get("direction") == "improving")
        declining = sum(1 for t in trends.values() if t.get("direction") == "declining")

        return {
            "total_metrics": len(trends),
            "improving": improving,
            "declining": declining,
            "stable": len(trends) - improving - declining,
            "overall": "improving" if improving > declining else "declining" if declining > improving else "stable",
        }
