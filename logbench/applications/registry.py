"""LLM Application Registry — tracks all AI applications, their models, and health."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class AppStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    MAINTENANCE = "maintenance"


class LLMApplication:
    """Represents a registered LLM application."""

    def __init__(
        self,
        name: str,
        owner: str = "",
        models: list[str] | None = None,
        environment: str = "production",
        description: str = "",
    ) -> None:
        self.id = f"app_{uuid.uuid4().hex[:8]}"
        self.name = name
        self.owner = owner
        self.models = models or []
        self.environment = environment
        self.description = description
        self.status = AppStatus.HEALTHY
        self.datasets: list[str] = []
        self.prompts: list[str] = []
        self.evaluations: list[str] = []
        self.alerts: list[dict[str, Any]] = []
        self.deployments: list[dict[str, Any]] = []
        self.metrics: dict[str, Any] = {}
        self.created_at = datetime.now(UTC).isoformat()
        self.updated_at = self.created_at
        self.tags: list[str] = []
        self.config: dict[str, Any] = {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "name": self.name, "owner": self.owner,
            "models": self.models, "environment": self.environment,
            "description": self.description, "status": self.status.value,
            "datasets": self.datasets, "prompts": self.prompts,
            "evaluations": self.evaluations, "alerts": self.alerts,
            "deployments": self.deployments, "metrics": self.metrics,
            "created_at": self.created_at, "updated_at": self.updated_at,
            "tags": self.tags, "config": self.config,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LLMApplication:
        app = cls(
            name=data["name"], owner=data.get("owner", ""),
            models=data.get("models", []), environment=data.get("environment", "production"),
            description=data.get("description", ""),
        )
        app.id = data.get("id", app.id)
        app.status = AppStatus(data.get("status", "healthy"))
        app.datasets = data.get("datasets", [])
        app.prompts = data.get("prompts", [])
        app.evaluations = data.get("evaluations", [])
        app.alerts = data.get("alerts", [])
        app.deployments = data.get("deployments", [])
        app.metrics = data.get("metrics", {})
        app.created_at = data.get("created_at", app.created_at)
        app.updated_at = data.get("updated_at", app.updated_at)
        app.tags = data.get("tags", [])
        app.config = data.get("config", {})
        return app


class ApplicationRegistry:
    """Central registry for all LLM applications."""

    def __init__(self, storage_path: str = "applications") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._apps: dict[str, LLMApplication] = {}
        self._load()

    def _load(self) -> None:
        index = self.path / "registry.json"
        if index.exists():
            data = json.loads(index.read_text())
            for app_data in data:
                app = LLMApplication.from_dict(app_data)
                self._apps[app.id] = app

    def _save(self) -> None:
        (self.path / "registry.json").write_text(
            json.dumps([app.to_dict() for app in self._apps.values()], indent=2)
        )

    def register(
        self,
        name: str,
        owner: str = "",
        models: list[str] | None = None,
        environment: str = "production",
        description: str = "",
        tags: list[str] | None = None,
    ) -> LLMApplication:
        """Register a new LLM application."""
        app = LLMApplication(name, owner, models, environment, description)
        if tags:
            app.tags = tags
        self._apps[app.id] = app
        self._save()
        logger.info("Registered application %s: %s", app.id, name)
        return app

    def get(self, app_id: str) -> LLMApplication | None:
        return self._apps.get(app_id)

    def get_by_name(self, name: str) -> LLMApplication | None:
        for app in self._apps.values():
            if app.name == name:
                return app
        return None

    def list_apps(
        self,
        environment: str | None = None,
        status: str | None = None,
        owner: str | None = None,
        tag: str | None = None,
    ) -> list[LLMApplication]:
        """List applications with optional filters."""
        results = list(self._apps.values())
        if environment:
            results = [a for a in results if a.environment == environment]
        if status:
            results = [a for a in results if a.status.value == status]
        if owner:
            results = [a for a in results if a.owner == owner]
        if tag:
            results = [a for a in results if tag in a.tags]
        return results

    def update_status(self, app_id: str, status: AppStatus) -> bool:
        app = self._apps.get(app_id)
        if not app:
            return False
        app.status = status
        app.updated_at = datetime.now(UTC).isoformat()
        self._save()
        return True

    def add_evaluation(self, app_id: str, eval_id: str) -> bool:
        app = self._apps.get(app_id)
        if not app:
            return False
        app.evaluations.append(eval_id)
        app.updated_at = datetime.now(UTC).isoformat()
        self._save()
        return True

    def add_alert(self, app_id: str, alert: dict[str, Any]) -> bool:
        app = self._apps.get(app_id)
        if not app:
            return False
        alert["timestamp"] = datetime.now(UTC).isoformat()
        app.alerts.append(alert)
        app.updated_at = datetime.now(UTC).isoformat()
        self._save()
        return True

    def add_deployment(self, app_id: str, deployment: dict[str, Any]) -> bool:
        app = self._apps.get(app_id)
        if not app:
            return False
        deployment["timestamp"] = datetime.now(UTC).isoformat()
        app.deployments.append(deployment)
        app.updated_at = datetime.now(UTC).isoformat()
        self._save()
        return True

    def update_metrics(self, app_id: str, metrics: dict[str, Any]) -> bool:
        app = self._apps.get(app_id)
        if not app:
            return False
        app.metrics.update(metrics)
        app.updated_at = datetime.now(UTC).isoformat()
        self._save()
        return True

    def get_health_summary(self) -> dict[str, Any]:
        """Get overall health summary across all applications."""
        apps = list(self._apps.values())
        status_counts = {}
        for app in apps:
            status_counts[app.status.value] = status_counts.get(app.status.value, 0) + 1

        total_alerts = sum(len(a.alerts) for a in apps)
        all_models = set()
        for app in apps:
            all_models.update(app.models)

        return {
            "total_applications": len(apps),
            "status_distribution": status_counts,
            "healthy": status_counts.get("healthy", 0),
            "degraded": status_counts.get("degraded", 0),
            "unhealthy": status_counts.get("unhealthy", 0),
            "total_alerts": total_alerts,
            "unique_models": len(all_models),
            "models": list(all_models),
            "environments": list({a.environment for a in apps}),
        }

    def delete(self, app_id: str) -> bool:
        if app_id in self._apps:
            del self._apps[app_id]
            self._save()
            return True
        return False
