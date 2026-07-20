"""Tests for Pydantic models."""

from datetime import datetime, timezone

from logbench.models import (
    Cluster,
    Difficulty,
    EdgeCaseType,
    EvalDataset,
    EvalItem,
    Judgment,
    ModelResult,
    RegressionResult,
    Report,
    Trace,
    TraceStatus,
)


def test_trace_creation():
    t = Trace(
        trace_id="t001",
        timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        user_query="test",
        assistant_response="response",
    )
    assert t.trace_id == "t001"
    assert t.latency == 0.0
    assert t.feedback is None
    assert t.metadata == {}


def test_trace_with_metadata():
    t = Trace(
        trace_id="t002",
        timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        user_query="q",
        assistant_response="a",
        metadata={"source": "web"},
    )
    assert t.metadata["source"] == "web"


def test_cluster_creation():
    c = Cluster(cluster_id=1, trace_ids=["t1", "t2"], size=2)
    assert c.cluster_id == 1
    assert c.is_edge_case is False
    assert c.edge_case_types == []


def test_cluster_edge_case():
    c = Cluster(
        cluster_id=2,
        trace_ids=["t1"],
        size=1,
        is_edge_case=True,
        edge_case_types=[EdgeCaseType.SMALL_CLUSTER],
        edge_case_confidence=0.9,
    )
    assert c.is_edge_case is True
    assert EdgeCaseType.SMALL_CLUSTER in c.edge_case_types


def test_judgment_creation():
    j = Judgment(cluster_id=1, label="test", difficulty=Difficulty.EASY, quality=8)
    assert j.quality == 8
    assert j.hallucination is False


def test_judgment_quality_range():
    j = Judgment(cluster_id=1, label="test", difficulty="medium", quality=10)
    assert j.quality == 10


def test_eval_item():
    item = EvalItem(
        id="e001",
        prompt="test",
        expected_behavior="response",
        label="test",
        difficulty="easy",
    )
    assert item.id == "e001"
    assert item.edge_case is False


def test_eval_dataset():
    ds = EvalDataset(version="2026-07-01", items=[], total_clusters=5)
    assert ds.version == "2026-07-01"
    assert ds.new_clusters == 0


def test_model_result():
    r = ModelResult(model_name="gpt-4o", accuracy=0.85, hallucination_rate=0.02)
    assert r.model_name == "gpt-4o"
    assert r.pass_rate == 0.0


def test_regression_result():
    a = ModelResult(model_name="A", accuracy=0.8)
    b = ModelResult(model_name="B", accuracy=0.9)
    r = RegressionResult(model_a=a, model_b=b, deltas={"accuracy": 0.1})
    assert r.deltas["accuracy"] == 0.1


def test_report():
    r = Report(title="Test", period="2026-07-01")
    assert r.title == "Test"
    assert r.total_traces == 0


def test_trace_status_enum():
    assert TraceStatus.RAW.value == "raw"
    assert TraceStatus.CLEANED.value == "cleaned"
    assert TraceStatus.JUDGED.value == "judged"


def test_difficulty_enum():
    assert Difficulty.EASY.value == "easy"
    assert Difficulty.EXPERT.value == "expert"
