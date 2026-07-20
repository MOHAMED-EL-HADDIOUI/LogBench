"""Experiment tracker — records and compares evaluation experiments."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ExperimentTracker:
    """Track, compare, and manage evaluation experiments."""

    def __init__(self, storage_path: str = "experiments") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._experiments: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        """Load experiments from disk."""
        index_path = self.path / "index.json"
        if index_path.exists():
            self._experiments = json.loads(index_path.read_text())

    def _save(self) -> None:
        """Save experiments index."""
        index_path = self.path / "index.json"
        index_path.write_text(json.dumps(self._experiments, indent=2, default=str))

    def create(
        self,
        name: str,
        model: str,
        config: dict[str, Any] | None = None,
    ) -> str:
        """Create a new experiment. Returns experiment ID."""
        exp_id = f"exp_{uuid.uuid4().hex[:8]}"
        experiment = {
            "id": exp_id,
            "name": name,
            "model": model,
            "config": config or {},
            "status": "created",
            "created_at": datetime.now(UTC).isoformat(),
            "metrics": {},
            "tags": [],
            "notes": "",
        }
        self._experiments.append(experiment)
        self._save()
        logger.info("Created experiment %s: %s", exp_id, name)
        return exp_id

    def log_metrics(self, exp_id: str, metrics: dict[str, float]) -> None:
        """Log metrics to an experiment."""
        for exp in self._experiments:
            if exp["id"] == exp_id:
                exp["metrics"].update(metrics)
                exp["status"] = "running"
                exp["updated_at"] = datetime.now(UTC).isoformat()
                self._save()
                return
        logger.warning("Experiment %s not found", exp_id)

    def complete(self, exp_id: str, notes: str = "") -> None:
        """Mark experiment as completed."""
        for exp in self._experiments:
            if exp["id"] == exp_id:
                exp["status"] = "completed"
                exp["notes"] = notes
                exp["completed_at"] = datetime.now(UTC).isoformat()
                self._save()
                return

    def tag(self, exp_id: str, tags: list[str]) -> None:
        """Add tags to an experiment."""
        for exp in self._experiments:
            if exp["id"] == exp_id:
                exp["tags"] = list(set(exp["tags"]) | set(tags))
                self._save()
                return

    def get(self, exp_id: str) -> dict[str, Any] | None:
        """Get experiment by ID."""
        for exp in self._experiments:
            if exp["id"] == exp_id:
                return exp
        return None

    def list_experiments(
        self,
        status: str | None = None,
        model: str | None = None,
        tag: str | None = None,
    ) -> list[dict[str, Any]]:
        """List experiments with optional filters."""
        results = self._experiments
        if status:
            results = [e for e in results if e["status"] == status]
        if model:
            results = [e for e in results if e["model"] == model]
        if tag:
            results = [e for e in results if tag in e.get("tags", [])]
        return results

    def compare(self, exp_ids: list[str]) -> dict[str, Any]:
        """Compare multiple experiments."""
        experiments = [self.get(eid) for eid in exp_ids]
        experiments = [e for e in experiments if e]

        if not experiments:
            return {"error": "No experiments found"}

        all_metrics = set()
        for exp in experiments:
            all_metrics.update(exp.get("metrics", {}).keys())

        comparison = {}
        for metric in all_metrics:
            comparison[metric] = {}
            for exp in experiments:
                comparison[metric][exp["id"]] = exp.get("metrics", {}).get(metric)

        # Find best per metric
        best = {}
        for metric, values in comparison.items():
            valid = {k: v for k, v in values.items() if v is not None}
            if valid:
                best[metric] = max(valid, key=lambda k: valid[k] or 0)

        return {
            "experiments": [e["id"] for e in experiments],
            "metrics": comparison,
            "best_per_metric": best,
        }

    def get_leaderboard(self, metric: str = "accuracy", top_k: int = 10) -> list[dict[str, Any]]:
        """Get leaderboard sorted by a metric."""
        ranked = []
        for exp in self._experiments:
            val = exp.get("metrics", {}).get(metric)
            if val is not None:
                ranked.append({
                    "id": exp["id"],
                    "name": exp["name"],
                    "model": exp["model"],
                    metric: val,
                    "status": exp["status"],
                })
        ranked.sort(key=lambda x: x[metric], reverse=True)
        return ranked[:top_k]
