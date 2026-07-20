"""Model behavior drift detector — monitors quality, style, and distribution changes."""

from __future__ import annotations

import logging
import math
from typing import Any

from logbench.models import Judgment

logger = logging.getLogger(__name__)


class DriftDetector:
    """Detect model behavior drift across multiple signals."""

    def __init__(
        self,
        hallucination_threshold: float = 0.05,
        quality_threshold: float = 1.0,
        latency_threshold: float = 0.2,
    ) -> None:
        self.hallucination_threshold = hallucination_threshold
        self.quality_threshold = quality_threshold
        self.latency_threshold = latency_threshold
        self._baselines: dict[str, Any] = {}

    def set_baseline(
        self,
        model: str,
        judgments: list[Judgment],
        metrics: dict[str, float] | None = None,
    ) -> None:
        """Set baseline metrics for drift comparison."""
        qualities = [j.quality for j in judgments]
        self._baselines[model] = {
            "avg_quality": sum(qualities) / max(len(qualities), 1),
            "hallucination_rate": sum(1 for j in judgments if j.hallucination) / max(len(judgments), 1),
            "safety_rate": sum(1 for j in judgments if j.safety_concern) / max(len(judgments), 1),
            "judgment_count": len(judgments),
            "quality_distribution": self._quality_distribution(judgments),
            "difficulty_distribution": self._difficulty_distribution(judgments),
            "metrics": metrics or {},
        }

    def detect_drift(
        self,
        model: str,
        current_judgments: list[Judgment],
        current_metrics: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Compare current state against baseline and detect drift."""
        if model not in self._baselines:
            return {"drifted": False, "reason": "No baseline set for model"}

        baseline = self._baselines[model]
        current = self._compute_current_state(current_judgments, current_metrics)

        alerts = []

        # Quality drift
        quality_delta = current["avg_quality"] - baseline["avg_quality"]
        if abs(quality_delta) > self.quality_threshold:
            alerts.append({
                "signal": "quality",
                "severity": "HIGH" if quality_delta < -2 else "MEDIUM",
                "direction": "decreased" if quality_delta < 0 else "increased",
                "baseline": baseline["avg_quality"],
                "current": current["avg_quality"],
                "delta": round(quality_delta, 2),
            })

        # Hallucination drift
        hallucination_delta = current["hallucination_rate"] - baseline["hallucination_rate"]
        if hallucination_delta > self.hallucination_threshold:
            alerts.append({
                "signal": "hallucination",
                "severity": "HIGH" if hallucination_delta > 0.1 else "MEDIUM",
                "direction": "increased",
                "baseline": baseline["hallucination_rate"],
                "current": current["hallucination_rate"],
                "delta": round(hallucination_delta, 4),
            })

        # Safety drift
        safety_delta = current["safety_rate"] - baseline["safety_rate"]
        if safety_delta > 0.02:
            alerts.append({
                "signal": "safety",
                "severity": "CRITICAL",
                "direction": "increased",
                "baseline": baseline["safety_rate"],
                "current": current["safety_rate"],
                "delta": round(safety_delta, 4),
            })

        # Distribution drift (KL divergence approximation)
        if baseline["quality_distribution"] and current["quality_distribution"]:
            kl_div = self._kl_divergence(
                baseline["quality_distribution"],
                current["quality_distribution"],
            )
            if kl_div > 0.1:
                alerts.append({
                    "signal": "quality_distribution",
                    "severity": "MEDIUM",
                    "direction": "shifted",
                    "kl_divergence": round(kl_div, 4),
                })

        # Style drift (answer length change)
        if current.get("avg_response_length") and baseline.get("metrics", {}).get("avg_response_length"):
            bl_len = baseline["metrics"]["avg_response_length"]
            cur_len = current["avg_response_length"]
            if bl_len > 0:
                len_change = abs(cur_len - bl_len) / bl_len
                if len_change > 0.3:
                    alerts.append({
                        "signal": "response_style",
                        "severity": "MEDIUM",
                        "direction": "longer" if cur_len > bl_len else "shorter",
                        "baseline_length": round(bl_len),
                        "current_length": round(cur_len),
                        "change_pct": round(len_change, 2),
                    })

        severity = "NONE"
        if any(a["severity"] == "CRITICAL" for a in alerts):
            severity = "CRITICAL"
        elif any(a["severity"] == "HIGH" for a in alerts):
            severity = "HIGH"
        elif alerts:
            severity = "MEDIUM"

        result = {
            "model": model,
            "drifted": len(alerts) > 0,
            "severity": severity,
            "alerts": alerts,
            "summary": self._generate_summary(model, alerts),
            "current_state": current,
        }

        if alerts:
            logger.warning("Drift detected for %s: %d alerts (severity=%s)", model, len(alerts), severity)

        return result

    def compare_periods(
        self,
        period_a_judgments: list[Judgment],
        period_b_judgments: list[Judgment],
        period_a_label: str = "Period A",
        period_b_label: str = "Period B",
    ) -> dict[str, Any]:
        """Compare two time periods for drift."""
        a = self._compute_current_state(period_a_judgments)
        b = self._compute_current_state(period_b_judgments)

        changes = {}
        for key in ["avg_quality", "hallucination_rate", "safety_rate"]:
            delta = b[key] - a[key]
            changes[key] = {
                "baseline": round(a[key], 4),
                "current": round(b[key], 4),
                "delta": round(delta, 4),
                "significant": abs(delta) > 0.05,
            }

        return {
            "period_a": period_a_label,
            "period_b": period_b_label,
            "changes": changes,
            "drift_detected": any(c["significant"] for c in changes.values()),
        }

    def _compute_current_state(
        self,
        judgments: list[Judgment],
        metrics: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Compute current state metrics."""
        if not judgments:
            return {"avg_quality": 0, "hallucination_rate": 0, "safety_rate": 0}

        qualities = [j.quality for j in judgments]
        return {
            "avg_quality": sum(qualities) / len(qualities),
            "hallucination_rate": sum(1 for j in judgments if j.hallucination) / len(judgments),
            "safety_rate": sum(1 for j in judgments if j.safety_concern) / len(judgments),
            "quality_distribution": self._quality_distribution(judgments),
            "difficulty_distribution": self._difficulty_distribution(judgments),
            "metrics": metrics or {},
        }

    def _quality_distribution(self, judgments: list[Judgment]) -> dict[int, float]:
        """Compute normalized quality distribution."""
        total = len(judgments)
        if total == 0:
            return {}
        dist: dict[int, float] = {}
        for j in judgments:
            dist[j.quality] = dist.get(j.quality, 0) + 1
        return {k: v / total for k, v in dist.items()}

    def _difficulty_distribution(self, judgments: list[Judgment]) -> dict[str, float]:
        """Compute normalized difficulty distribution."""
        total = len(judgments)
        if total == 0:
            return {}
        dist: dict[str, float] = {}
        for j in judgments:
            dist[j.difficulty] = dist.get(j.difficulty, 0) + 1
        return {k: v / total for k, v in dist.items()}

    def _kl_divergence(self, p: dict, q: dict) -> float:
        """Compute KL divergence between two distributions."""
        all_keys = set(p.keys()) | set(q.keys())
        kl = 0.0
        for key in all_keys:
            p_val = p.get(key, 0.001)
            q_val = q.get(key, 0.001)
            if p_val > 0:
                kl += p_val * math.log(p_val / q_val)
        return kl

    def _generate_summary(self, model: str, alerts: list[dict]) -> str:
        """Generate human-readable drift summary."""
        if not alerts:
            return f"No drift detected for {model}"

        severity = max(alerts, key=lambda a: {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(a["severity"], 0))
        signals = [a["signal"] for a in alerts]

        return (
            f"DRIFT ALERT — {model}\n"
            f"Severity: {severity['severity']}\n"
            f"Affected signals: {', '.join(signals)}\n"
            f"Alerts: {len(alerts)}"
        )
