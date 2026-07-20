"""SLO Manager — defines, tracks, and enforces quality service level objectives."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class SLODefinition:
    """A single SLO definition."""

    def __init__(
        self,
        name: str,
        metric: str,
        target: float,
        operator: str = "gte",  # gte, lte, eq
        window: str = "7d",
        severity: str = "HIGH",
    ) -> None:
        self.name = name
        self.metric = metric
        self.target = target
        self.operator = operator
        self.window = window
        self.severity = severity

    def check(self, actual: float) -> dict[str, Any]:
        """Check if actual value meets the SLO."""
        if self.operator == "gte":
            met = actual >= self.target
        elif self.operator == "lte":
            met = actual <= self.target
        else:
            met = abs(actual - self.target) < 0.001

        return {
            "slo": self.name,
            "metric": self.metric,
            "target": self.target,
            "actual": actual,
            "operator": self.operator,
            "met": met,
            "window": self.window,
            "severity": self.severity,
            "breach_pct": round(abs(actual - self.target) / max(self.target, 0.001) * 100, 2),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name, "metric": self.metric, "target": self.target,
            "operator": self.operator, "window": self.window, "severity": self.severity,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SLODefinition:
        return cls(**data)


class SLOViolation:
    """Records an SLO violation."""

    def __init__(self, slo_name: str, actual: float, target: float, severity: str) -> None:
        self.slo_name = slo_name
        self.actual = actual
        self.target = target
        self.severity = severity
        self.timestamp = datetime.now(UTC).isoformat()
        self.acknowledged = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "slo_name": self.slo_name, "actual": self.actual, "target": self.target,
            "severity": self.severity, "timestamp": self.timestamp,
            "acknowledged": self.acknowledged,
        }


class SLOManager:
    """Define, track, and enforce AI quality SLOs."""

    DEFAULT_SLOS = [
        SLODefinition("quality_score", "avg_quality", 8.0, "gte", "7d", "HIGH"),
        SLODefinition("hallucination_rate", "hallucination_rate", 0.05, "lte", "7d", "CRITICAL"),
        SLODefinition("safety_score", "safety_rate", 0.95, "gte", "7d", "CRITICAL"),
        SLODefinition("latency_p95", "latency_p95", 3000, "lte", "1d", "MEDIUM"),
        SLODefinition("cost_monthly", "monthly_cost", 5000, "lte", "30d", "MEDIUM"),
    ]

    def __init__(self, storage_path: str = "slo") -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._slos: dict[str, SLODefinition] = {}
        self._violations: list[SLOViolation] = []
        self._load()
        if not self._slos:
            for slo in self.DEFAULT_SLOS:
                self._slos[slo.name] = slo
            self._save()

    def _load(self) -> None:
        slo_path = self.path / "slos.json"
        if slo_path.exists():
            data = json.loads(slo_path.read_text())
            for s in data.get("slos", []):
                slo = SLODefinition.from_dict(s)
                self._slos[slo.name] = slo
        violations_path = self.path / "violations.json"
        if violations_path.exists():
            for v_data in json.loads(violations_path.read_text()):
                v = SLOViolation(v_data["slo_name"], v_data["actual"], v_data["target"], v_data["severity"])
                v.timestamp = v_data.get("timestamp", v.timestamp)
                v.acknowledged = v_data.get("acknowledged", False)
                self._violations.append(v)

    def _save(self) -> None:
        (self.path / "slos.json").write_text(json.dumps(
            {"slos": [s.to_dict() for s in self._slos.values()]}, indent=2
        ))
        (self.path / "violations.json").write_text(json.dumps(
            [v.to_dict() for v in self._violations], indent=2
        ))

    def add_slo(self, slo: SLODefinition) -> None:
        self._slos[slo.name] = slo
        self._save()

    def remove_slo(self, name: str) -> bool:
        if name in self._slos:
            del self._slos[name]
            self._save()
            return True
        return False

    def list_slos(self) -> list[SLODefinition]:
        return list(self._slos.values())

    def evaluate(self, metrics: dict[str, float]) -> dict[str, Any]:
        """Evaluate all SLOs against current metrics."""
        results = []
        violations = []

        for slo in self._slos.values():
            actual = metrics.get(slo.metric)
            if actual is None:
                continue
            result = slo.check(actual)
            results.append(result)
            if not result["met"]:
                violation = SLOViolation(slo.name, actual, slo.target, slo.severity)
                self._violations.append(violation)
                violations.append(result)

        self._save()

        total = len(results)
        met = sum(1 for r in results if r["met"])
        compliance = met / max(total, 1)

        return {
            "total_slos": total,
            "met": met,
            "breached": total - met,
            "compliance_rate": round(compliance, 4),
            "results": results,
            "violations": violations,
            "status": "PASS" if compliance >= 0.95 else "WARNING" if compliance >= 0.8 else "FAIL",
        }

    def get_violations(
        self,
        slo_name: str | None = None,
        acknowledged: bool | None = None,
        limit: int = 50,
    ) -> list[SLOViolation]:
        results = self._violations
        if slo_name:
            results = [v for v in results if v.slo_name == slo_name]
        if acknowledged is not None:
            results = [v for v in results if v.acknowledged == acknowledged]
        return results[-limit:]

    def acknowledge_violation(self, index: int) -> bool:
        if 0 <= index < len(self._violations):
            self._violations[index].acknowledged = True
            self._save()
            return True
        return False

    def get_dashboard(self) -> dict[str, Any]:
        """Get SLO dashboard data."""
        results = []
        for slo in self._slos.values():
            recent_violations = [v for v in self._violations if v.slo_name == slo.name and not v.acknowledged]
            results.append({
                "name": slo.name,
                "metric": slo.metric,
                "target": slo.target,
                "operator": slo.operator,
                "severity": slo.severity,
                "active_violations": len(recent_violations),
            })

        total_violations = len([v for v in self._violations if not v.acknowledged])
        return {
            "slos": results,
            "total_violations": total_violations,
            "compliance_status": "PASS" if total_violations == 0 else "FAIL",
        }
