"""Root cause analyzer — automatic debugging of model failures."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import Cluster, Judgment, RegressionResult, Trace

logger = logging.getLogger(__name__)


class RootCauseAnalyzer:
    """Automatically analyze root causes of model failures and regressions."""

    def __init__(self) -> None:
        self._investigation_history: list[dict[str, Any]] = []

    def investigate(
        self,
        regression: RegressionResult,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
    ) -> dict[str, Any]:
        """Deep investigation of a regression."""
        judgment_map = {j.cluster_id: j for j in judgments}
        trace_map = {t.trace_id: t for t in traces}

        # Identify failing clusters
        failing_clusters = self._identify_failing_clusters(clusters, judgments, regression)

        # Analyze failure patterns
        failure_patterns = self._analyze_failure_patterns(failing_clusters, trace_map, judgment_map)

        # Check environmental factors
        env_factors = self._check_environmental_factors(traces, regression)

        # Generate root cause hypothesis
        root_causes = self._hypothesize_causes(failure_patterns, env_factors, regression)

        # Generate fix recommendations
        fixes = self._recommend_fixes(root_causes, failure_patterns)

        investigation = {
            "regression_summary": regression.summary,
            "failing_clusters": [
                {
                    "cluster_id": c.cluster_id,
                    "label": judgment_map.get(c.cluster_id, Judgment(
                        cluster_id=c.cluster_id, label="unknown", difficulty="medium", quality=5
                    )).label,
                    "size": c.size,
                    "quality": judgment_map.get(c.cluster_id, Judgment(
                        cluster_id=c.cluster_id, label="unknown", difficulty="medium", quality=5
                    )).quality,
                }
                for c in failing_clusters
            ],
            "failure_patterns": failure_patterns,
            "environmental_factors": env_factors,
            "root_causes": root_causes,
            "recommended_fixes": fixes,
            "confidence": self._compute_confidence(failure_patterns, root_causes),
        }

        self._investigation_history.append(investigation)
        logger.info(
            "Investigation complete: %d root causes, %d fixes recommended",
            len(root_causes), len(fixes),
        )
        return investigation

    def _identify_failing_clusters(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        regression: RegressionResult,
    ) -> list[Cluster]:
        """Identify clusters contributing to regression."""
        judgment_map = {j.cluster_id: j for j in judgments}
        failing = []

        # Focus on hallucination regressions
        if regression.deltas.get("hallucination_rate", 0) > 0.02:
            for c in clusters:
                j = judgment_map.get(c.cluster_id)
                if j and j.hallucination:
                    failing.append(c)

        # Focus on accuracy regressions
        if regression.deltas.get("accuracy", 0) < -0.05:
            for c in clusters:
                j = judgment_map.get(c.cluster_id)
                if j and j.quality <= 5:
                    failing.append(c)

        # If no specific failures found, get low-quality clusters
        if not failing:
            for c in clusters:
                j = judgment_map.get(c.cluster_id)
                if j and j.quality <= 4:
                    failing.append(c)

        return failing

    def _analyze_failure_patterns(
        self,
        failing_clusters: list[Cluster],
        trace_map: dict[str, Trace],
        judgment_map: dict[int, Judgment],
    ) -> list[dict[str, Any]]:
        """Analyze patterns across failing clusters."""
        patterns = []

        # Query length pattern
        query_lengths = []
        for c in failing_clusters:
            for tid in c.trace_ids:
                if tid in trace_map:
                    query_lengths.append(len(trace_map[tid].user_query.split()))

        if query_lengths:
            avg_len = sum(query_lengths) / len(query_lengths)
            patterns.append({
                "pattern": "query_length",
                "description": f"Average query length in failures: {avg_len:.0f} words",
                "count": len(query_lengths),
            })

        # Intent pattern
        intent_counts: dict[str, int] = {}
        for c in failing_clusters:
            j = judgment_map.get(c.cluster_id)
            if j:
                intent_counts[j.label] = intent_counts.get(j.label, 0) + 1

        for intent, count in sorted(intent_counts.items(), key=lambda x: x[1], reverse=True):
            patterns.append({
                "pattern": "intent",
                "intent": intent,
                "description": f"Intent '{intent}' has {count} failing clusters",
                "count": count,
            })

        # Model pattern
        model_counts: dict[str, int] = {}
        for c in failing_clusters:
            for tid in c.trace_ids:
                if tid in trace_map:
                    model = trace_map[tid].model
                    model_counts[model] = model_counts.get(model, 0) + 1

        for model, count in model_counts.items():
            patterns.append({
                "pattern": "model",
                "model": model,
                "description": f"Model '{model}' has {count} failure traces",
                "count": count,
            })

        return patterns

    def _check_environmental_factors(
        self, traces: list[Trace], regression: RegressionResult
    ) -> dict[str, Any]:
        """Check environmental factors that might contribute to regression."""
        factors = {}

        # Model version change
        factors["model_change"] = {
            "baseline": regression.model_a.model_name,
            "candidate": regression.model_b.model_name,
            "changed": regression.model_a.model_name != regression.model_b.model_name,
        }

        # Latency analysis
        latencies = [t.latency for t in traces if t.latency > 0]
        if latencies:
            avg_latency = sum(latencies) / len(latencies)
            factors["latency"] = {
                "avg_ms": round(avg_latency, 1),
                "high_latency_traces": sum(1 for l in latencies if l > 2000),
            }

        # Token usage
        tokens = [t.tokens for t in traces if t.tokens > 0]
        if tokens:
            factors["tokens"] = {
                "avg": round(sum(tokens) / len(tokens)),
                "max": max(tokens),
            }

        return factors

    def _hypothesize_causes(
        self,
        patterns: list[dict],
        env_factors: dict,
        regression: RegressionResult,
    ) -> list[dict[str, Any]]:
        """Generate root cause hypotheses."""
        causes = []

        # Check for specific failure patterns
        intent_patterns = [p for p in patterns if p["pattern"] == "intent"]
        if intent_patterns:
            top_intent = intent_patterns[0]
            causes.append({
                "cause": f"Model struggles with '{top_intent.get('intent', 'unknown')}' intent",
                "evidence": f"{top_intent['count']} failing clusters for this intent",
                "confidence": 0.7,
                "category": "model_capability",
            })

        # Check for query complexity
        query_lengths = [p for p in patterns if p["pattern"] == "query_length"]
        if query_lengths:
            avg_len = query_lengths[0].get("description", "")
            causes.append({
                "cause": f"Query complexity may exceed model capabilities ({avg_len})",
                "evidence": "Average query length in failures",
                "confidence": 0.5,
                "category": "complexity",
            })

        # Model change
        if env_factors.get("model_change", {}).get("changed"):
            causes.append({
                "cause": f"Model version changed: {regression.model_a.model_name} → {regression.model_b.model_name}",
                "evidence": "Different model versions in comparison",
                "confidence": 0.9,
                "category": "model_change",
            })

        # If no specific causes found
        if not causes:
            causes.append({
                "cause": "Multiple factors may be contributing — needs deeper investigation",
                "evidence": "No single dominant pattern detected",
                "confidence": 0.3,
                "category": "multi_factor",
            })

        return causes

    def _recommend_fixes(
        self, causes: list[dict], patterns: list[dict]
    ) -> list[dict[str, Any]]:
        """Generate fix recommendations based on root causes."""
        fixes = []

        for cause in causes:
            category = cause.get("category", "")

            if category == "model_capability":
                fixes.append({
                    "fix": "Fine-tune model on failing intent data",
                    "priority": "HIGH",
                    "effort": "HIGH",
                    "expected_impact": "10-20% accuracy improvement",
                })
                fixes.append({
                    "fix": "Add few-shot examples for failing intents to prompt",
                    "priority": "MEDIUM",
                    "effort": "LOW",
                    "expected_impact": "5-15% accuracy improvement",
                })

            elif category == "model_change":
                fixes.append({
                    "fix": "Review model changelog for breaking changes",
                    "priority": "HIGH",
                    "effort": "LOW",
                    "expected_impact": "Identifies root cause",
                })
                fixes.append({
                    "fix": "A/B test with previous model version",
                    "priority": "MEDIUM",
                    "effort": "MEDIUM",
                    "expected_impact": "Confirms regression source",
                })

            elif category == "complexity":
                fixes.append({
                    "fix": "Implement query decomposition for complex queries",
                    "priority": "MEDIUM",
                    "effort": "HIGH",
                    "expected_impact": "Handle complex queries better",
                })

        # Always recommend adding evaluation cases
        fixes.append({
            "fix": "Add evaluation cases for identified failure patterns",
            "priority": "MEDIUM",
            "effort": "LOW",
            "expected_impact": "Better regression detection",
        })

        return fixes

    def _compute_confidence(self, patterns: list[dict], causes: list[dict]) -> float:
        """Compute confidence in the investigation."""
        if not causes:
            return 0.0
        avg_confidence = sum(c.get("confidence", 0) for c in causes) / len(causes)
        pattern_bonus = min(0.2, len(patterns) * 0.05)
        return min(1.0, avg_confidence + pattern_bonus)
