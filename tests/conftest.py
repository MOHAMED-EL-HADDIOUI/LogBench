"""Shared test fixtures."""

from __future__ import annotations

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from logbench.config import AppConfig
from logbench.models import Trace
from logbench.storage.sqlite import SQLiteStorage


@pytest.fixture
def tmp_dir():
    """Temporary directory for test files."""
    import os
    d = tempfile.mkdtemp()
    yield Path(d)
    # Windows: SQLite may hold file locks, retry cleanup
    import shutil
    for _ in range(3):
        try:
            shutil.rmtree(d, ignore_errors=True)
            break
        except Exception:
            import time
            time.sleep(0.1)


@pytest.fixture
def db_path(tmp_dir):
    """Temporary SQLite database path."""
    return str(tmp_dir / "test.db")


@pytest.fixture
def storage(db_path):
    """Fresh SQLite storage instance."""
    return SQLiteStorage(db_path)


@pytest.fixture
def config():
    """Default test configuration."""
    return AppConfig()


@pytest.fixture
def sample_traces():
    """Sample trace objects for testing."""
    return [
        Trace(
            trace_id=f"t{i:03d}",
            timestamp=datetime(2026, 7, 1, 10, i * 5, tzinfo=timezone.utc),
            user_query=query,
            assistant_response=response,
            latency=latency,
            model="gpt-4o-mini",
            tokens=tokens,
            feedback=feedback,
        )
        for i, (query, response, latency, tokens, feedback) in enumerate(
            [
                ("How do I reset my password?", "Go to Settings > Security > Change Password.", 245, 128, "thumbs_up"),
                ("I forgot my password", "Click Forgot Password on the login page.", 312, 156, "thumbs_up"),
                ("What's the weather?", "I don't have access to real-time weather data.", 189, 98, "thumbs_down"),
                ("Explain quantum computing", "Quantum computing uses qubits that can be 0 and 1.", 456, 245, "thumbs_up"),
                ("Write a sort function", "def sort_list(lst): return sorted(lst)", 178, 112, "thumbs_up"),
                ("My API returns 500", "Check server logs and database connection.", 523, 189, "thumbs_up"),
                ("reset my password please", "Go to Settings > Security > Change Password.", 267, 134, "thumbs_up"),
                ("What is ML?", "Machine learning is a subset of AI.", 298, 178, "thumbs_up"),
            ],
            start=0,
        )
    ]


@pytest.fixture
def sample_embeddings():
    """Sample embeddings for testing."""
    import random

    random.seed(42)
    return [[random.random() for _ in range(384)] for _ in range(8)]


@pytest.fixture
def sample_clusters(sample_traces):
    """Sample cluster objects."""
    from logbench.models import Cluster

    return [
        Cluster(
            cluster_id=0,
            trace_ids=["t000", "t001", "t006"],
            label="Password Recovery",
            size=3,
            is_edge_case=False,
            representative_samples=["How do I reset my password?"],
        ),
        Cluster(
            cluster_id=1,
            trace_ids=["t002"],
            label="Weather Query",
            size=1,
            is_edge_case=True,
            edge_case_types=["small_cluster"],
            representative_samples=["What's the weather?"],
        ),
        Cluster(
            cluster_id=2,
            trace_ids=["t003", "t007"],
            label="Education",
            size=2,
            is_edge_case=False,
            representative_samples=["Explain quantum computing"],
        ),
        Cluster(
            cluster_id=3,
            trace_ids=["t004"],
            label="Code Generation",
            size=1,
            is_edge_case=True,
            edge_case_types=["small_cluster"],
            representative_samples=["Write a sort function"],
        ),
    ]


@pytest.fixture
def sample_judgments():
    """Sample judgment objects."""
    from logbench.models import Judgment

    return [
        Judgment(cluster_id=0, label="Password Recovery", difficulty="easy", quality=8, reason="Clear instructions"),
        Judgment(cluster_id=1, label="Weather Query", difficulty="easy", quality=5, reason="Cannot fulfill"),
        Judgment(cluster_id=2, label="Education", difficulty="medium", quality=9, reason="Good explanation"),
        Judgment(cluster_id=3, label="Code Generation", difficulty="easy", quality=7, reason="Working code"),
    ]


@pytest.fixture
def sample_jsonl(tmp_dir):
    """Write sample traces to a JSONL file and return its path."""
    import json

    path = tmp_dir / "sample.jsonl"
    traces = [
        {"trace_id": "t001", "timestamp": "2026-07-01T10:00:00Z", "user_query": "How do I reset my password?", "assistant_response": "Go to Settings.", "latency": 245, "model": "gpt-4o-mini", "tokens": 128, "feedback": "thumbs_up"},
        {"trace_id": "t002", "timestamp": "2026-07-01T10:05:00Z", "user_query": "What's the weather?", "assistant_response": "I don't have weather data.", "latency": 189, "model": "gpt-4o-mini", "tokens": 98, "feedback": "thumbs_down"},
    ]
    with open(path, "w") as f:
        for t in traces:
            f.write(json.dumps(t) + "\n")
    return path
