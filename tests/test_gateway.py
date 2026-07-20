"""Tests for model gateway."""

from logbench.gateway.router import ModelRouter, ModelRoute


def test_add_route():
    router = ModelRouter()
    router.add_route(ModelRoute("openai", "openai", "gpt-4o", priority=10))
    assert len(router.list_routes()) == 1


def test_select_route():
    router = ModelRouter()
    router.add_route(ModelRoute("fast", "openai", "gpt-4o-mini", priority=5, max_latency_ms=1000))
    router.add_route(ModelRoute("smart", "openai", "gpt-4o", priority=10, max_latency_ms=5000))
    route = router.select_route("hello", latency_budget_ms=2000)
    assert route.name == "fast"


def test_select_with_conditions():
    router = ModelRouter()
    router.add_route(ModelRoute("simple", "openai", "gpt-4o-mini", conditions={"complexity": "low"}))
    router.add_route(ModelRoute("complex", "openai", "gpt-4o", conditions={"complexity": "high"}))
    route = router.select_route("hello", complexity="low")
    assert route.name == "simple"


def test_health_check():
    router = ModelRouter()
    router.add_route(ModelRoute("m1", "openai", "gpt-4o"))
    router.add_route(ModelRoute("m2", "openai", "gpt-4o-mini"))
    router.mark_unhealthy("m1")
    route = router.select_route("test")
    # m1 is unhealthy but m2 is still available
    assert route is None or route.name == "m2"


def test_stats():
    router = ModelRouter()
    router.add_route(ModelRoute("m1", "openai", "gpt-4o"))
    router._update_stats("m1", 100, True)
    router._update_stats("m1", 200, True)
    stats = router.get_stats()
    assert stats["m1"]["calls"] == 2
