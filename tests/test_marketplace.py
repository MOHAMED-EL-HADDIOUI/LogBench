"""Tests for plugin marketplace."""

import tempfile
from logbench.marketplace.plugins import PluginRegistry


def test_register_plugin():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PluginRegistry(tmpdir)
        meta = registry.register("custom-metric", "1.0.0", "metric", author="test", description="A test metric")
        assert meta.name == "custom-metric"
        assert meta.version == "1.0.0"


def test_list_plugins():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PluginRegistry(tmpdir)
        registry.register("eval1", "1.0", "evaluator")
        registry.register("metric1", "1.0", "metric")
        evaluators = registry.list_plugins(plugin_type="evaluator")
        assert len(evaluators) == 1


def test_marketplace_overview():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PluginRegistry(tmpdir)
        registry.register("p1", "1.0", "evaluator")
        registry.register("p2", "1.0", "metric")
        overview = registry.get_marketplace()
        assert overview["total_plugins"] == 2
        assert "evaluator" in overview["by_type"]
