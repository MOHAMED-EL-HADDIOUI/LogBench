"""Tests for autonomous evaluation agents."""

from logbench.agents.evaluation_agent import EvaluationAgent
from logbench.agents.analyzer import ResultAnalyzer
from logbench.agents.optimizer import CoverageOptimizer
from logbench.agents.recommendation import RecommendationEngine
from logbench.models import Cluster, Judgment, Trace
from datetime import datetime, timezone


def test_analyzer_basic(sample_clusters, sample_judgments, sample_traces):
    analyzer = ResultAnalyzer()
    result = analyzer.analyze(sample_clusters, sample_judgments, sample_traces)
    assert "summary" in result
    assert result["summary"]["total_clusters"] == 4
    assert result["avg_quality"] > 0


def test_analyzer_detects_regressions():
    from logbench.models import ModelResult, RegressionResult

    analyzer = ResultAnalyzer()
    reg = RegressionResult(
        model_a=ModelResult(model_name="A", accuracy=0.9),
        model_b=ModelResult(model_name="B", accuracy=0.7),
        deltas={"accuracy": -0.2, "hallucination_rate": 0.15},
    )
    issues = analyzer.detect_regression_issues([reg])
    assert len(issues) == 2
    assert any(i["type"] == "hallucination_regression" for i in issues)
    assert any(i["type"] == "accuracy_regression" for i in issues)


def test_optimizer_finds_gaps(sample_clusters, sample_judgments, sample_traces):
    optimizer = CoverageOptimizer()
    gaps = optimizer.find_gaps(sample_clusters, sample_judgments, sample_traces)
    assert isinstance(gaps, list)
    assert all("type" in g for g in gaps)


def test_optimizer_coverage_score(sample_clusters, sample_judgments):
    optimizer = CoverageOptimizer()
    score = optimizer.compute_coverage_score(sample_clusters, sample_judgments)
    assert "overall" in score
    assert "grade" in score
    assert score["overall"] >= 0


def test_recommendation_engine(sample_clusters, sample_judgments):
    from logbench.agents.analyzer import ResultAnalyzer

    analyzer = ResultAnalyzer()
    analysis = analyzer.analyze(sample_clusters, sample_judgments, [])

    engine = RecommendationEngine()
    recs = engine.generate(
        analysis=analysis,
        regression_issues=[],
        coverage_gaps=[],
        clusters=sample_clusters,
        judgments=sample_judgments,
    )
    assert isinstance(recs, list)
    assert all("category" in r for r in recs)
