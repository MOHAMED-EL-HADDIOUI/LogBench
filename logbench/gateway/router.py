"""Model Gateway — intelligent routing, fallback, and cost optimization."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class ModelRoute:
    """A routing rule for model selection."""

    def __init__(
        self,
        name: str,
        provider: str,
        model: str,
        conditions: dict[str, Any] | None = None,
        priority: int = 0,
        max_latency_ms: float = 5000,
        cost_per_1k: float = 0.0,
    ) -> None:
        self.name = name
        self.provider = provider
        self.model = model
        self.conditions = conditions or {}
        self.priority = priority
        self.max_latency_ms = max_latency_ms
        self.cost_per_1k = cost_per_1k


class ModelRouter:
    """Intelligent model routing with fallback chains."""

    def __init__(self) -> None:
        self._routes: list[ModelRoute] = []
        self._fallback_chains: dict[str, list[str]] = {}
        self._stats: dict[str, dict[str, Any]] = {}
        self._health: dict[str, bool] = {}

    def add_route(self, route: ModelRoute) -> None:
        """Add a routing rule."""
        self._routes.append(route)
        self._routes.sort(key=lambda r: r.priority, reverse=True)
        self._health[route.name] = True

    def set_fallback(self, primary: str, fallbacks: list[str]) -> None:
        """Set fallback chain for a route."""
        self._fallback_chains[primary] = fallbacks

    def select_route(
        self,
        query: str,
        complexity: str = "medium",
        latency_budget_ms: float = 5000,
        cost_budget: float | None = None,
    ) -> ModelRoute | None:
        """Select the best route based on conditions."""
        for route in self._routes:
            if not self._health.get(route.name, True):
                continue
            if route.max_latency_ms > latency_budget_ms:
                continue
            if cost_budget and route.cost_per_1k > cost_budget:
                continue

            # Check conditions
            if route.conditions:
                if "complexity" in route.conditions:
                    if route.conditions["complexity"] != complexity:
                        continue
                if "min_query_length" in route.conditions:
                    if len(query.split()) < route.conditions["min_query_length"]:
                        continue

            return route

        return self._routes[0] if self._routes else None

    def call(
        self,
        query: str,
        route_name: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Call a model through the gateway."""
        if route_name:
            route = next((r for r in self._routes if r.name == route_name), None)
        else:
            route = self.select_route(query, **kwargs)

        if not route:
            return {"error": "No available route"}

        start = time.time()
        try:
            result = self._call_provider(route.provider, route.model, query)
            latency = (time.time() - start) * 1000

            # Update stats
            self._update_stats(route.name, latency, True)

            return {
                "route": route.name,
                "provider": route.provider,
                "model": route.model,
                "latency_ms": round(latency, 1),
                "result": result,
            }
        except Exception as e:
            latency = (time.time() - start) * 1000
            self._update_stats(route.name, latency, False)

            # Try fallback
            fallbacks = self._fallback_chains.get(route.name, [])
            for fb_name in fallbacks:
                fb_route = next((r for r in self._routes if r.name == fb_name), None)
                if fb_route and self._health.get(fb_route.name, True):
                    try:
                        result = self._call_provider(fb_route.provider, fb_route.model, query)
                        return {
                            "route": fb_route.name,
                            "provider": fb_route.provider,
                            "model": fb_route.model,
                            "fallback": True,
                            "original_route": route.name,
                            "result": result,
                        }
                    except Exception:
                        continue

            return {"error": str(e), "route": route.name}

    def _call_provider(self, provider: str, model: str, query: str) -> str:
        """Call a specific provider."""
        if provider == "openai":
            import os
            api_key = os.environ.get("OPENAI_API_KEY", "")
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "messages": [{"role": "user", "content": query}]},
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        elif provider == "anthropic":
            import os
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
            resp = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                json={"model": model, "max_tokens": 1024, "messages": [{"role": "user", "content": query}]},
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]
        elif provider == "ollama":
            import os
            base = os.environ.get("OLLAMA_URL", "http://localhost:11434")
            resp = httpx.post(
                f"{base}/api/chat",
                json={"model": model, "messages": [{"role": "user", "content": query}], "stream": False},
                timeout=120,
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]
        raise ValueError(f"Unknown provider: {provider}")

    def _update_stats(self, route_name: str, latency_ms: float, success: bool) -> None:
        if route_name not in self._stats:
            self._stats[route_name] = {"calls": 0, "successes": 0, "total_latency": 0}
        stats = self._stats[route_name]
        stats["calls"] += 1
        if success:
            stats["successes"] += 1
        stats["total_latency"] += latency_ms
        stats["avg_latency"] = stats["total_latency"] / stats["calls"]
        stats["success_rate"] = stats["successes"] / stats["calls"]

    def mark_unhealthy(self, route_name: str) -> None:
        self._health[route_name] = False

    def mark_healthy(self, route_name: str) -> None:
        self._health[route_name] = True

    def get_stats(self) -> dict[str, dict[str, Any]]:
        return self._stats.copy()

    def list_routes(self) -> list[dict[str, Any]]:
        return [
            {"name": r.name, "provider": r.provider, "model": r.model,
             "priority": r.priority, "healthy": self._health.get(r.name, True)}
            for r in self._routes
        ]
