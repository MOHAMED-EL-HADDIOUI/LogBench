"""Simple forecasting for cost, quality, and usage prediction."""

from __future__ import annotations

import statistics
from typing import Any


class Forecaster:
    """Simple time-series forecasting using linear regression and moving averages."""

    def forecast(
        self,
        values: list[float],
        periods: int = 7,
        method: str = "linear",
    ) -> dict[str, Any]:
        """Forecast future values."""
        if len(values) < 3:
            return {"forecast": [], "method": "insufficient_data"}

        if method == "linear":
            forecasted = self._linear_forecast(values, periods)
        elif method == "moving_average":
            forecasted = self._moving_average_forecast(values, periods)
        else:
            forecasted = self._linear_forecast(values, periods)

        # Compute confidence
        recent_volatility = statistics.stdev(values[-min(10, len(values)):]) if len(values) > 1 else 0
        confidence = max(0.3, 1.0 - recent_volatility / max(statistics.mean(values), 0.001))

        current = values[-1]
        trend = forecasted[-1] - current if forecasted else 0

        return {
            "forecast": forecasted,
            "method": method,
            "current_value": round(current, 4),
            "predicted_value": round(forecasted[-1], 4) if forecasted else None,
            "trend": round(trend, 4),
            "trend_direction": "up" if trend > 0.01 else "down" if trend < -0.01 else "flat",
            "confidence": round(confidence, 3),
            "periods": periods,
        }

    def forecast_cost(
        self,
        daily_costs: list[float],
        days: int = 30,
    ) -> dict[str, Any]:
        """Forecast cost for the next N days."""
        result = self.forecast(daily_costs, days)
        total_predicted = sum(result.get("forecast", []))
        current_monthly = sum(daily_costs[-30:]) if len(daily_costs) >= 30 else sum(daily_costs)

        return {
            **result,
            "monthly_forecast": round(total_predicted, 2),
            "current_monthly": round(current_monthly, 2),
            "predicted_change": round(total_predicted - current_monthly, 2),
            "predicted_change_pct": round(
                (total_predicted - current_monthly) / max(current_monthly, 0.01) * 100, 1
            ),
        }

    def forecast_quality(
        self,
        daily_scores: list[float],
        days: int = 14,
    ) -> dict[str, Any]:
        """Forecast quality score trajectory."""
        result = self.forecast(daily_scores, days)
        return {
            **result,
            "risk_level": "high" if result.get("trend_direction") == "down" else "low",
        }

    def _linear_forecast(self, values: list[float], periods: int) -> list[float]:
        """Linear regression forecast."""
        n = len(values)
        x_mean = (n - 1) / 2
        y_mean = statistics.mean(values)

        numerator = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        slope = numerator / max(denominator, 1)
        intercept = y_mean - slope * x_mean

        return [round(slope * (n + i) + intercept, 4) for i in range(periods)]

    def _moving_average_forecast(self, values: list[float], periods: int) -> list[float]:
        """Moving average forecast."""
        window = min(7, len(values))
        avg = statistics.mean(values[-window:])
        trend = (values[-1] - values[-window]) / max(window, 1)

        return [round(avg + trend * (i + 1), 4) for i in range(periods)]
