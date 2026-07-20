"""Tests for synthetic generation."""

from logbench.generation.synthetic import SyntheticGenerator
from logbench.generation.mutation import MutationEngine
from logbench.generation.scenarios import ScenarioBuilder
from logbench.models import EvalItem, Trace
from datetime import datetime, timezone


def test_synthetic_generator_from_cluster():
    gen = SyntheticGenerator()
    traces = [
        Trace(trace_id=f"t{i}", timestamp=datetime.now(timezone.utc),
              user_query="How do I reset my password?", assistant_response="Go to settings.")
        for i in range(5)
    ]
    items = gen.generate_from_cluster(traces, "password_reset", count=3)
    assert len(items) > 0
    assert all(isinstance(item, EvalItem) for item in items)


def test_mutation_engine():
    engine = MutationEngine()
    item = EvalItem(id="e1", prompt="How do I reset my password?", expected_behavior="Go to settings", label="test", difficulty="easy")
    mutated = engine.mutate(item, count=3)
    assert len(mutated) > 0
    assert all(m.prompt != item.prompt for m in mutated)


def test_scenario_builder():
    builder = ScenarioBuilder()
    traces = [
        Trace(trace_id=f"t{i}", timestamp=datetime.now(timezone.utc),
              user_query=q, assistant_response="response")
        for i, q in enumerate([
            "How do I reset my password?",
            "I can't login to my account",
            "Charged twice for subscription",
            "App crashes on startup",
            "How do I configure the API?",
        ])
    ]
    scenarios = builder.build_scenarios(traces)
    assert len(scenarios) > 0
    assert all("name" in s for s in scenarios)
