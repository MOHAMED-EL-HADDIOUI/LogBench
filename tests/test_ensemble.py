"""Tests for multi-agent judge ensemble."""

from logbench.judge.ensemble import JudgeEnsemble
from logbench.config import JudgeConfig
from logbench.models import Cluster, Trace
from datetime import datetime, timezone


def test_ensemble_build_prompt():
    config = JudgeConfig(provider="openai", model="gpt-4o-mini")
    ensemble = JudgeEnsemble(config)

    cluster = Cluster(cluster_id=1, trace_ids=["t1"], size=1, label="test")
    traces = [
        Trace(
            trace_id="t1",
            timestamp=datetime.now(timezone.utc),
            user_query="How do I reset my password?",
            assistant_response="Go to Settings > Security > Change Password.",
        )
    ]

    prompt = ensemble._build_prompt(cluster, traces, "Evaluate quality.")
    assert "Cluster: 1" in prompt
    assert "password" in prompt
