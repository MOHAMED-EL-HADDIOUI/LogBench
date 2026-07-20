"""Tenant manager — multi-tenant isolation and resource management."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class TenantManager:
    """Manage multi-tenant isolation, quotas, and resource access."""

    def __init__(self, storage_path: str = "tenants") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._tenants: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        index = self.path / "tenants.json"
        if index.exists():
            self._tenants = json.loads(index.read_text())

    def _save(self) -> None:
        (self.path / "tenants.json").write_text(json.dumps(self._tenants, indent=2))

    def create_tenant(
        self,
        name: str,
        plan: str = "free",
        owner: str = "",
    ) -> dict[str, Any]:
        """Create a new tenant."""
        tenant_id = f"tenant_{uuid.uuid4().hex[:8]}"
        quotas = self._plan_quotas(plan)

        tenant = {
            "id": tenant_id,
            "name": name,
            "plan": plan,
            "owner": owner,
            "quotas": quotas,
            "usage": {k: 0 for k in quotas},
            "api_keys": [],
            "created_at": datetime.now(UTC).isoformat(),
            "status": "active",
        }

        self._tenants[tenant_id] = tenant
        self._save()
        logger.info("Created tenant %s: %s (plan=%s)", tenant_id, name, plan)
        return tenant

    def get_tenant(self, tenant_id: str) -> dict[str, Any] | None:
        return self._tenants.get(tenant_id)

    def list_tenants(self) -> list[dict[str, Any]]:
        return list(self._tenants.values())

    def update_usage(self, tenant_id: str, resource: str, amount: int = 1) -> bool:
        """Update tenant resource usage. Returns False if quota exceeded."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return False

        current = tenant["usage"].get(resource, 0)
        limit = tenant["quotas"].get(resource, float("inf"))

        if current + amount > limit:
            logger.warning("Tenant %s quota exceeded for %s", tenant_id, resource)
            return False

        tenant["usage"][resource] = current + amount
        self._save()
        return True

    def check_quota(self, tenant_id: str, resource: str) -> dict[str, Any]:
        """Check remaining quota for a resource."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return {"allowed": False, "reason": "tenant_not_found"}

        used = tenant["usage"].get(resource, 0)
        limit = tenant["quotas"].get(resource, float("inf"))
        remaining = max(0, limit - used)

        return {
            "allowed": used < limit,
            "used": used,
            "limit": limit,
            "remaining": remaining,
            "utilization": round(used / max(limit, 1), 3),
        }

    def create_api_key(self, tenant_id: str, name: str = "default") -> str:
        """Create an API key for a tenant."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")

        key = f"lb_{uuid.uuid4().hex}"
        tenant["api_keys"].append({
            "key": key,
            "name": name,
            "created_at": datetime.now(UTC).isoformat(),
        })
        self._save()
        return key

    def validate_api_key(self, api_key: str) -> str | None:
        """Validate an API key and return tenant_id."""
        for tenant_id, tenant in self._tenants.items():
            for key_entry in tenant.get("api_keys", []):
                if key_entry["key"] == api_key:
                    return tenant_id
        return None

    def upgrade_plan(self, tenant_id: str, new_plan: str) -> bool:
        """Upgrade tenant plan."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return False

        tenant["plan"] = new_plan
        tenant["quotas"] = self._plan_quotas(new_plan)
        self._save()
        logger.info("Upgraded tenant %s to plan %s", tenant_id, new_plan)
        return True

    def delete_tenant(self, tenant_id: str) -> bool:
        """Delete a tenant."""
        if tenant_id in self._tenants:
            del self._tenants[tenant_id]
            self._save()
            return True
        return False

    def get_usage_stats(self, tenant_id: str) -> dict[str, Any]:
        """Get comprehensive usage statistics."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return {}

        stats = {}
        for resource, limit in tenant["quotas"].items():
            used = tenant["usage"].get(resource, 0)
            stats[resource] = {
                "used": used,
                "limit": limit,
                "remaining": max(0, limit - used),
                "utilization": round(used / max(limit, 1), 3),
            }
        return stats

    def _plan_quotas(self, plan: str) -> dict[str, int]:
        """Get quotas for a plan."""
        plans = {
            "free": {"traces": 10_000, "evaluations": 100, "clusters": 50, "api_calls": 1_000},
            "pro": {"traces": 500_000, "evaluations": 5_000, "clusters": 500, "api_calls": 50_000},
            "enterprise": {"traces": 10_000_000, "evaluations": 100_000, "clusters": 10_000, "api_calls": 1_000_000},
        }
        return plans.get(plan, plans["free"])
