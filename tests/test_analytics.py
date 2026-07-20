"""Tests for analytics module."""

from logbench.analytics.trends import TrendAnalyzer
from logbench.analytics.forecasting import Forecaster


def test_trend_analyzer():
    analyzer = TrendAnalyzer()
    for i in range(10):
        analyzer.add_data_point(f"2026-07-{i+1:02d}", {"quality": 7 + i * 0.1})
    result = analyzer.analyze("quality")
    assert result["direction"] == "improving"
    assert result["slope"] > 0


def test_trend_stable():
    analyzer = TrendAnalyzer()
    for i in range(10):
        analyzer.add_data_point(f"2026-07-{i+1:02d}", {"quality": 8.0})
    result = analyzer.analyze("quality")
    assert result["direction"] == "stable"


def test_trend_summary():
    analyzer = TrendAnalyzer()
    for i in range(5):
        analyzer.add_data_point(f"d{i}", {"q": 7 + i * 0.2, "c": 100 - i * 5})
    summary = analyzer.get_summary()
    assert summary["improving"] + summary["declining"] + summary["stable"] > 0


def test_forecast_linear():
    forecaster = Forecaster()
    values = [10, 12, 14, 16, 18]
    result = forecaster.forecast(values, periods=3)
    assert len(result["forecast"]) == 3
    assert result["predicted_value"] > 18


def test_forecast_cost():
    forecaster = Forecaster()
    costs = [100 + i * 5 for i in range(30)]
    result = forecaster.forecast_cost(costs, days=30)
    assert "monthly_forecast" in result
    assert result["predicted_change"] > 0


def test_forecast_insufficient_data():
    forecaster = Forecaster()
    result = forecaster.forecast([1, 2], periods=3)
    assert result["method"] == "insufficient_data"
