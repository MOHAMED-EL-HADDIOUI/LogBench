"""Tests for experiment tracking."""

import tempfile
from logbench.experiments.tracker import ExperimentTracker


def test_create_experiment():
    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ExperimentTracker(tmpdir)
        exp_id = tracker.create("test_exp", "gpt-4o")
        assert exp_id.startswith("exp_")
        exp = tracker.get(exp_id)
        assert exp["name"] == "test_exp"
        assert exp["status"] == "created"


def test_log_metrics():
    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ExperimentTracker(tmpdir)
        exp_id = tracker.create("test", "gpt-4o")
        tracker.log_metrics(exp_id, {"accuracy": 0.85, "latency": 200})
        exp = tracker.get(exp_id)
        assert exp["metrics"]["accuracy"] == 0.85


def test_leaderboard():
    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ExperimentTracker(tmpdir)
        e1 = tracker.create("exp1", "gpt-4o")
        e2 = tracker.create("exp2", "claude-3.5")
        tracker.log_metrics(e1, {"accuracy": 0.9})
        tracker.log_metrics(e2, {"accuracy": 0.85})
        board = tracker.get_leaderboard("accuracy")
        assert board[0]["id"] == e1


def test_compare():
    with tempfile.TemporaryDirectory() as tmpdir:
        tracker = ExperimentTracker(tmpdir)
        e1 = tracker.create("exp1", "gpt-4o")
        e2 = tracker.create("exp2", "claude")
        tracker.log_metrics(e1, {"acc": 0.9, "lat": 100})
        tracker.log_metrics(e2, {"acc": 0.85, "lat": 150})
        result = tracker.compare([e1, e2])
        assert "metrics" in result
