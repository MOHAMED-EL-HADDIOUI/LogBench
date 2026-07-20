"""Prompt registry — version, compare, and manage prompts."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class PromptRegistry:
    """Version-controlled prompt management with evaluation tracking."""

    def __init__(self, storage_path: str = "prompts") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._registry: dict[str, list[dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        """Load prompt registry from disk."""
        index_path = self.path / "registry.json"
        if index_path.exists():
            self._registry = json.loads(index_path.read_text())

    def _save(self) -> None:
        """Save prompt registry."""
        index_path = self.path / "registry.json"
        index_path.write_text(json.dumps(self._registry, indent=2, default=str))

    def register(
        self,
        name: str,
        template: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Register a new prompt version. Returns version string."""
        if name not in self._registry:
            self._registry[name] = []

        versions = self._registry[name]
        version_num = len(versions) + 1
        version_str = f"v{version_num}.0"

        content_hash = hashlib.sha256(template.encode()).hexdigest()[:12]

        entry = {
            "version": version_str,
            "template": template,
            "hash": content_hash,
            "metadata": metadata or {},
            "created_at": datetime.now(UTC).isoformat(),
            "evaluations": [],
            "is_active": True,
        }

        # Deactivate previous versions
        for v in versions:
            v["is_active"] = False

        versions.append(entry)
        self._save()
        logger.info("Registered prompt %s version %s", name, version_str)
        return version_str

    def get(self, name: str, version: str | None = None) -> dict[str, Any] | None:
        """Get a prompt version (latest if version not specified)."""
        versions = self._registry.get(name, [])
        if not versions:
            return None
        if version:
            for v in versions:
                if v["version"] == version:
                    return v
            return None
        return versions[-1]

    def get_template(self, name: str, version: str | None = None) -> str:
        """Get prompt template text."""
        entry = self.get(name, version)
        return entry["template"] if entry else ""

    def list_prompts(self) -> list[str]:
        """List all registered prompt names."""
        return list(self._registry.keys())

    def list_versions(self, name: str) -> list[dict[str, Any]]:
        """List all versions of a prompt."""
        versions = self._registry.get(name, [])
        return [
            {
                "version": v["version"],
                "hash": v["hash"],
                "is_active": v["is_active"],
                "created_at": v["created_at"],
                "eval_count": len(v.get("evaluations", [])),
            }
            for v in versions
        ]

    def log_evaluation(
        self,
        name: str,
        version: str,
        metrics: dict[str, float],
    ) -> None:
        """Log evaluation results for a prompt version."""
        for v in self._registry.get(name, []):
            if v["version"] == version:
                v["evaluations"].append({
                    "timestamp": datetime.now(UTC).isoformat(),
                    "metrics": metrics,
                })
                self._save()
                return

    def compare_versions(self, name: str, v1: str, v2: str) -> dict[str, Any]:
        """Compare two versions of a prompt."""
        ver1 = self.get(name, v1)
        ver2 = self.get(name, v2)

        if not ver1 or not ver2:
            return {"error": "Version not found"}

        evals1 = ver1.get("evaluations", [])
        evals2 = ver2.get("evaluations", [])

        avg_metrics1 = self._average_metrics(evals1)
        avg_metrics2 = self._average_metrics(evals2)

        improvements = {}
        for metric in set(avg_metrics1.keys()) | set(avg_metrics2.keys()):
            v1_val = avg_metrics1.get(metric, 0)
            v2_val = avg_metrics2.get(metric, 0)
            improvements[metric] = {
                v1: round(v1_val, 4),
                v2: round(v2_val, 4),
                "delta": round(v2_val - v1_val, 4),
                "better": v2 if v2_val > v1_val else v1,
            }

        return {
            "prompt": name,
            "v1": v1,
            "v2": v2,
            "comparisons": improvements,
            "recommended": self._recommend_version(improvements, v1, v2),
        }

    def rollback(self, name: str, version: str) -> bool:
        """Rollback to a specific version (make it active)."""
        versions = self._registry.get(name, [])
        for v in versions:
            if v["version"] == version:
                for ver in versions:
                    ver["is_active"] = ver["version"] == version
                self._save()
                logger.info("Rolled back %s to %s", name, version)
                return True
        return False

    def get_active(self, name: str) -> dict[str, Any] | None:
        """Get the currently active version of a prompt."""
        for v in self._registry.get(name, []):
            if v.get("is_active"):
                return v
        return None

    def _average_metrics(self, evaluations: list[dict]) -> dict[str, float]:
        """Compute average metrics from evaluations."""
        if not evaluations:
            return {}
        all_metrics: dict[str, list[float]] = {}
        for eval_entry in evaluations:
            for k, v in eval_entry.get("metrics", {}).items():
                all_metrics.setdefault(k, []).append(float(v))
        return {k: sum(v) / len(v) for k, v in all_metrics.items()}

    def _recommend_version(
        self, comparisons: dict, v1: str, v2: str
    ) -> str:
        """Recommend the better version based on metrics."""
        v1_wins = 0
        v2_wins = 0
        for comp in comparisons.values():
            if comp["delta"] > 0:
                v2_wins += 1
            elif comp["delta"] < 0:
                v1_wins += 1
        return v2 if v2_wins > v1_wins else v1
