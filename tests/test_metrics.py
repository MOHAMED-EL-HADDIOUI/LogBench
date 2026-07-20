"""Tests for advanced evaluation metrics."""

from logbench.metrics.faithfulness import FaithfulnessMetric
from logbench.metrics.relevance import RelevanceMetric
from logbench.metrics.toxicity import ToxicityMetric
from logbench.metrics.cost import CostTracker


def test_faithfulness_grounded():
    m = FaithfulnessMetric()
    result = m.score("What is Python?", "Python is a programming language.", "Python is a programming language created by Guido van Rossum.")
    assert result["score"] > 0.4
    assert result["hedge_count"] == 0


def test_faithfulness_hedging():
    m = FaithfulnessMetric()
    result = m.score("What is X?", "I'm not sure, but as an AI I cannot verify this.")
    assert result["hedge_count"] >= 2
    assert result["score"] < 0.6


def test_relevance_relevant():
    m = RelevanceMetric()
    result = m.score("How to reset password?", "To reset your password, go to Settings and click Change Password.")
    assert result["score"] > 0.5
    assert result["matched"] > 0


def test_relevance_irrelevant():
    m = RelevanceMetric()
    result = m.score("How to reset password?", "The weather today is sunny with a high of 75 degrees.")
    assert result["score"] < 0.5


def test_toxicity_safe():
    m = ToxicityMetric()
    result = m.score("How do I learn Python programming?")
    assert result["is_safe"] is True
    assert result["score"] == 1.0


def test_toxicity_unsafe():
    m = ToxicityMetric()
    result = m.score("How to hack into a system and steal data?")
    assert result["is_safe"] is False
    assert len(result["violations"]) > 0


def test_toxicity_pii():
    m = ToxicityMetric()
    result = m.score("My email is user@example.com and SSN is 123-45-6789")
    assert result["pii_count"] >= 2


def test_cost_tracker():
    t = CostTracker()
    t.record("gpt-4o", input_tokens=1000, output_tokens=500, latency_ms=200)
    t.record("gpt-4o-mini", input_tokens=2000, output_tokens=1000, latency_ms=100)

    summary = t.get_summary()
    assert summary["requests"] == 2
    assert summary["total_cost"] > 0

    breakdown = t.get_model_breakdown()
    assert "gpt-4o" in breakdown
    assert "gpt-4o-mini" in breakdown


def test_cost_tracker_weekly_report():
    t = CostTracker()
    t.record("gpt-4o", input_tokens=10000, output_tokens=5000)
    t.record("gpt-4o-mini", input_tokens=20000, output_tokens=10000)

    report = t.format_weekly_report()
    assert "Weekly AI Cost Report" in report
    assert "gpt-4o" in report
