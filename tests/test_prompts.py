"""Tests for prompt registry."""

import tempfile
from logbench.prompts.registry import PromptRegistry


def test_register_prompt():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PromptRegistry(tmpdir)
        version = registry.register("customer_support", "You are a support agent. {query}")
        assert version == "v1.0"


def test_get_prompt():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PromptRegistry(tmpdir)
        registry.register("test", "template v1")
        registry.register("test", "template v2")
        latest = registry.get("test")
        assert latest["version"] == "v2.0"
        v1 = registry.get("test", "v1.0")
        assert v1["template"] == "template v1"


def test_list_versions():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PromptRegistry(tmpdir)
        registry.register("test", "v1")
        registry.register("test", "v2")
        registry.register("test", "v3")
        versions = registry.list_versions("test")
        assert len(versions) == 3


def test_compare_versions():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PromptRegistry(tmpdir)
        registry.register("test", "v1")
        registry.register("test", "v2")
        registry.log_evaluation("test", "v1.0", {"accuracy": 0.8})
        registry.log_evaluation("test", "v2.0", {"accuracy": 0.9})
        result = registry.compare_versions("test", "v1.0", "v2.0")
        assert result["recommended"] == "v2.0"


def test_rollback():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = PromptRegistry(tmpdir)
        registry.register("test", "v1")
        registry.register("test", "v2")
        registry.rollback("test", "v1.0")
        active = registry.get_active("test")
        assert active["version"] == "v1.0"
