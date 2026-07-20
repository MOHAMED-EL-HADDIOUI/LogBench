"""Tests for LLM Application Registry."""

import tempfile
from logbench.applications.registry import ApplicationRegistry, AppStatus


def test_register_app():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = ApplicationRegistry(tmpdir)
        app = registry.register("Customer Support AI", owner="support-team", models=["gpt-4o"])
        assert app.name == "Customer Support AI"
        assert app.status == AppStatus.HEALTHY


def test_list_apps():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = ApplicationRegistry(tmpdir)
        registry.register("App A", environment="production")
        registry.register("App B", environment="staging")
        prod = registry.list_apps(environment="production")
        assert len(prod) == 1


def test_health_summary():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = ApplicationRegistry(tmpdir)
        registry.register("App 1")
        registry.register("App 2")
        summary = registry.get_health_summary()
        assert summary["total_applications"] == 2
        assert summary["healthy"] == 2


def test_update_status():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = ApplicationRegistry(tmpdir)
        app = registry.register("Test")
        registry.update_status(app.id, AppStatus.DEGRADED)
        updated = registry.get(app.id)
        assert updated.status == AppStatus.DEGRADED
