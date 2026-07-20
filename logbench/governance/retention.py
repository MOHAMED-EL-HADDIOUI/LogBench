"""Data retention policies and GDPR compliance."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class RetentionPolicy:
    """Manage data retention, deletion, and GDPR compliance."""

    DEFAULT_POLICIES = {
        "traces": {"retention_days": 90, "auto_delete": False, "anonymize_after_days": 30},
        "evaluations": {"retention_days": 365, "auto_delete": True},
        "embeddings": {"retention_days": 180, "auto_delete": True},
        "audit_logs": {"retention_days": 730, "auto_delete": False},
        "user_data": {"retention_days": 365, "auto_delete": False, "gdpr_deletion": True},
    }

    def __init__(self, storage_path: str = "governance") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._policies: dict[str, dict[str, Any]] = self._load_policies()
        self._deletion_log: list[dict[str, Any]] = []
        self._load_deletion_log()

    def _load_policies(self) -> dict[str, dict[str, Any]]:
        path = self.path / "policies.json"
        if path.exists():
            return json.loads(path.read_text())
        return self.DEFAULT_POLICIES.copy()

    def _load_deletion_log(self) -> None:
        path = self.path / "deletions.json"
        if path.exists():
            self._deletion_log = json.loads(path.read_text())

    def _save(self) -> None:
        (self.path / "policies.json").write_text(json.dumps(self._policies, indent=2))
        (self.path / "deletions.json").write_text(json.dumps(self._deletion_log, indent=2))

    def set_policy(
        self,
        resource_type: str,
        retention_days: int,
        auto_delete: bool = False,
        anonymize_after_days: int | None = None,
        gdpr_deletion: bool = False,
    ) -> None:
        self._policies[resource_type] = {
            "retention_days": retention_days,
            "auto_delete": auto_delete,
            "anonymize_after_days": anonymize_after_days,
            "gdpr_deletion": gdpr_deletion,
        }
        self._save()

    def get_policy(self, resource_type: str) -> dict[str, Any] | None:
        return self._policies.get(resource_type)

    def list_policies(self) -> dict[str, dict[str, Any]]:
        return self._policies.copy()

    def check_compliance(self, resource_type: str, created_at: str) -> dict[str, Any]:
        """Check if a record complies with retention policy."""
        policy = self._policies.get(resource_type)
        if not policy:
            return {"compliant": True, "reason": "no_policy"}

        try:
            created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return {"compliant": True, "reason": "invalid_date"}

        now = datetime.now(UTC)
        age_days = (now - created).days

        retention = policy.get("retention_days", 365)
        expired = age_days > retention

        needs_anonymize = False
        anon_days = policy.get("anonymize_after_days")
        if anon_days and age_days > anon_days:
            needs_anonymize = True

        return {
            "compliant": not expired,
            "expired": expired,
            "age_days": age_days,
            "retention_days": retention,
            "needs_anonymize": needs_anonymize,
            "auto_delete": policy.get("auto_delete", False),
        }

    def request_deletion(
        self,
        user_id: str,
        resource_type: str,
        reason: str = "user_request",
    ) -> dict[str, Any]:
        """Handle GDPR deletion request."""
        request = {
            "user_id": user_id,
            "resource_type": resource_type,
            "reason": reason,
            "requested_at": datetime.now(UTC).isoformat(),
            "status": "pending",
            "completed_at": None,
        }

        policy = self._policies.get(resource_type, {})
        if not policy.get("gdpr_deletion", False):
            request["status"] = "rejected"
            request["reason_detail"] = "GDPR deletion not enabled for this resource"
        else:
            request["status"] = "approved"

        self._deletion_log.append(request)
        self._save()

        logger.info("Deletion request: user=%s resource=%s status=%s", user_id, resource_type, request["status"])
        return request

    def get_deletion_requests(
        self,
        user_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        results = self._deletion_log
        if user_id:
            results = [r for r in results if r["user_id"] == user_id]
        if status:
            results = [r for r in results if r["status"] == status]
        return results

    def get_compliance_report(self) -> dict[str, Any]:
        return {
            "policies": self._policies,
            "total_deletion_requests": len(self._deletion_log),
            "pending_requests": len([r for r in self._deletion_log if r["status"] == "pending"]),
            "completed_requests": len([r for r in self._deletion_log if r["status"] == "completed"]),
            "gdpr_enabled": any(p.get("gdpr_deletion") for p in self._policies.values()),
        }
