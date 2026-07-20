"""Tests for SQLite storage layer."""

from datetime import datetime, timezone

from logbench.models import (
    Cluster,
    EvalDataset,
    EvalItem,
    Judgment,
    ModelResult,
    RegressionResult,
    Trace,
    TraceStatus,
)


def test_upsert_and_get_trace(storage):
    trace = Trace(
        trace_id="t001",
        timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        user_query="hello",
        assistant_response="hi",
        latency=100,
        model="gpt-4o",
    )
    storage.upsert_trace(trace, TraceStatus.CLEANED)
    result = storage.get_trace("t001")
    assert result is not None
    assert result.trace_id == "t001"
    assert result.user_query == "hello"


def test_upsert_trace_update(storage):
    trace = Trace(
        trace_id="t001",
        timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        user_query="hello",
        assistant_response="hi",
    )
    storage.upsert_trace(trace)
    trace2 = Trace(
        trace_id="t001",
        timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        user_query="hello updated",
        assistant_response="hi",
    )
    storage.upsert_trace(trace2)
    result = storage.get_trace("t001")
    assert result.user_query == "hello updated"
    assert storage.count_traces() == 1


def test_get_trace_nonexistent(storage):
    assert storage.get_trace("nonexistent") is None


def test_list_traces(storage):
    for i in range(5):
        trace = Trace(
            trace_id=f"t{i:03d}",
            timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
            user_query=f"q{i}",
            assistant_response=f"a{i}",
        )
        storage.upsert_trace(trace, TraceStatus.CLEANED)
    traces = storage.list_traces()
    assert len(traces) == 5


def test_list_traces_by_status(storage):
    for i in range(3):
        trace = Trace(
            trace_id=f"t{i:03d}",
            timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
            user_query=f"q{i}",
            assistant_response=f"a{i}",
        )
        status = TraceStatus.CLEANED if i < 2 else TraceStatus.RAW
        storage.upsert_trace(trace, status)
    cleaned = storage.list_traces(status=TraceStatus.CLEANED)
    assert len(cleaned) == 2


def test_count_traces(storage):
    assert storage.count_traces() == 0
    for i in range(3):
        trace = Trace(
            trace_id=f"t{i:03d}",
            timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
            user_query=f"q{i}",
            assistant_response=f"a{i}",
        )
        storage.upsert_trace(trace)
    assert storage.count_traces() == 3


def test_content_hashes(storage):
    t1 = Trace(trace_id="t1", timestamp=datetime.now(timezone.utc), user_query="a", assistant_response="b", content_hash="hash1")
    t2 = Trace(trace_id="t2", timestamp=datetime.now(timezone.utc), user_query="c", assistant_response="d", content_hash="hash2")
    storage.upsert_trace(t1)
    storage.upsert_trace(t2)
    hashes = storage.get_content_hashes()
    assert len(hashes) == 2


def test_save_and_list_clusters(storage):
    c = Cluster(cluster_id=1, trace_ids=["t1", "t2"], label="test", size=2)
    storage.save_cluster(c)
    clusters = storage.list_clusters()
    assert len(clusters) == 1
    assert clusters[0].label == "test"


def test_get_cluster(storage):
    c = Cluster(cluster_id=1, trace_ids=["t1"], label="test", size=1)
    storage.save_cluster(c)
    result = storage.get_cluster(1)
    assert result is not None
    assert result.cluster_id == 1


def test_get_cluster_nonexistent(storage):
    assert storage.get_cluster(999) is None


def test_save_and_get_judgment(storage):
    j = Judgment(cluster_id=1, label="test", difficulty="easy", quality=8)
    storage.save_judgment(j)
    result = storage.get_judgment(1)
    assert result is not None
    assert result.quality == 8


def test_get_judgment_nonexistent(storage):
    assert storage.get_judgment(999) is None


def test_save_and_list_eval_datasets(storage):
    ds = EvalDataset(
        version="2026-07-01",
        items=[
            EvalItem(id="e1", prompt="p", expected_behavior="e", label="l", difficulty="easy")
        ],
        total_clusters=5,
    )
    storage.save_eval_dataset(ds)
    datasets = storage.list_eval_datasets()
    assert len(datasets) == 1
    assert datasets[0]["version"] == "2026-07-01"


def test_save_eval_dataset_update(storage):
    ds = EvalDataset(version="2026-07-01", items=[], total_clusters=5)
    storage.save_eval_dataset(ds)
    ds2 = EvalDataset(version="2026-07-01", items=[], total_clusters=8)
    storage.save_eval_dataset(ds2)
    datasets = storage.list_eval_datasets()
    assert len(datasets) == 1
    assert datasets[0]["total_clusters"] == 8


def test_save_and_list_regressions(storage):
    a = ModelResult(model_name="A", accuracy=0.8)
    b = ModelResult(model_name="B", accuracy=0.9)
    r = RegressionResult(model_a=a, model_b=b, deltas={"accuracy": 0.1})
    storage.save_regression(r)
    results = storage.list_regressions()
    assert len(results) == 1
    assert results[0].model_a.model_name == "A"


def test_update_trace_status(storage):
    trace = Trace(
        trace_id="t001",
        timestamp=datetime.now(timezone.utc),
        user_query="q",
        assistant_response="a",
    )
    storage.upsert_trace(trace, TraceStatus.RAW)
    storage.update_trace_status("t001", TraceStatus.CLEANED)
    traces = storage.list_traces(status=TraceStatus.CLEANED)
    assert len(traces) == 1
