"""Tests for regression engine."""

from logbench.regression.evaluator import RegressionEvaluator
from logbench.regression.compare import format_regression_summary
from logbench.config import AppConfig
from logbench.models import EvalItem, ModelResult, RegressionResult


def test_model_result():
    r = ModelResult(model_name="test", accuracy=0.85, hallucination_rate=0.02)
    assert r.model_name == "test"
    assert r.accuracy == 0.85
    assert r.pass_rate == 0.0


def test_format_regression_summary():
    a = ModelResult(model_name="A", accuracy=0.8, hallucination_rate=0.05)
    b = ModelResult(model_name="B", accuracy=0.9, hallucination_rate=0.02)
    r = RegressionResult(
        model_a=a,
        model_b=b,
        deltas={"accuracy": 0.1, "hallucination_rate": -0.03},
        summary="B is better",
    )
    text = format_regression_summary(r)
    assert "A" in text
    assert "B" in text
    assert "Accuracy" in text
