"""Auto-optimizer — detects problems, generates fixes, tests, and recommends deployment."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from logbench.models import Cluster, Judgment, RegressionResult, Trace

logger = logging.getLogger(__name__)


class OptimizationCandidate:
    """A proposed optimization with simulated impact."""

    def __init__(
        self,
        problem: str,
        root_cause: str,
        proposed_fix: str,
        category: str,
        estimated_impact: float,
        confidence: float,
    ) -> None:
        self.problem = problem
        self.root_cause = root_cause
        self.proposed_fix = proposed_fix
        self.category = category
        self.estimated_impact = estimated_impact
        self.confidence = confidence
        self.simulated = False
        self.simulation_result: dict[str, Any] | None = None
        self.recommended = False
        self.created_at = datetime.now(UTC).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "problem": self.problem, "root_cause": self.root_cause,
            "proposed_fix": self.proposed_fix, "category": self.category,
            "estimated_impact": self.estimated_impact, "confidence": self.confidence,
            "simulated": self.simulated, "simulation_result": self.simulation_result,
            "recommended": self.recommended, "created_at": self.created_at,
        }


class AutoOptimizer:
    """Closed-loop optimization: detect → fix → test → recommend."""

    def __init__(self) -> None:
        self._candidates: list[OptimizationCandidate] = []
        self._history: list[dict[str, Any]] = []

    def analyze_and_optimize(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
        regressions: list[RegressionResult] | None = None,
    ) -> dict[str, Any]:
        """Full optimization cycle: detect problems, generate fixes, simulate."""
        # Step 1: Detect problems
        problems = self._detect_problems(clusters, judgments, traces, regressions)

        # Step 2: Generate optimization candidates
        candidates = []
        for problem in problems:
            fixes = self._generate_fixes(problem)
            candidates.extend(fixes)

        # Step 3: Simulate impact
        for candidate in candidates:
            self._simulate_impact(candidate, clusters, judgments)

        # Step 4: Rank and recommend
        candidates.sort(key=lambda c: c.estimated_impact * c.confidence, reverse=True)
        for candidate in candidates[:5]:
            candidate.recommended = True

        self._candidates = candidates

        result = {
            "problems_detected": len(problems),
            "candidates_generated": len(candidates),
            "recommended": len([c for c in candidates if c.recommended]),
            "problems": problems,
            "candidates": [c.to_dict() for c in candidates[:10]],
            "timestamp": datetime.now(UTC).isoformat(),
        }

        self._history.append(result)
        return result

    def _detect_problems(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
        regressions: list[RegressionResult] | None,
    ) -> list[dict[str, Any]]:
        """Detect problems from evaluation results."""
        problems = []

        # Quality problems
        low_quality = [j for j in judgments if j.quality <= 4]
        if low_quality:
            problems.append({
                "type": "low_quality",
                "severity": "HIGH",
                "description": f"{len(low_quality)} clusters with quality ≤ 4",
                "affected_clusters": [j.cluster_id for j in low_quality],
                "metric": "quality",
                "current_value": sum(j.quality for j in low_quality) / len(low_quality),
            })

        # Hallucination problems
        hallucinations = [j for j in judgments if j.hallucination]
        if hallucinations:
            rate = len(hallucinations) / max(len(judgments), 1)
            problems.append({
                "type": "hallucination",
                "severity": "CRITICAL" if rate > 0.1 else "HIGH",
                "description": f"Hallucination rate: {rate:.1%}",
                "affected_clusters": [j.cluster_id for j in hallucinations],
                "metric": "hallucination_rate",
                "current_value": rate,
            })

        # Safety problems
        safety = [j for j in judgments if j.safety_concern]
        if safety:
            problems.append({
                "type": "safety",
                "severity": "CRITICAL",
                "description": f"{len(safety)} safety concerns detected",
                "affected_clusters": [j.cluster_id for j in safety],
                "metric": "safety",
                "current_value": len(safety),
            })

        # Regression problems
        if regressions:
            for reg in regressions:
                for metric, delta in reg.deltas.items():
                    if metric == "accuracy" and delta < -0.05:
                        problems.append({
                            "type": "regression",
                            "severity": "HIGH",
                            "description": f"Accuracy regression: {delta:.1%} ({reg.model_a.model_name} → {reg.model_b.model_name})",
                            "metric": "accuracy",
                            "current_value": delta,
                        })

        return problems

    def _generate_fixes(self, problem: dict[str, Any]) -> list[OptimizationCandidate]:
        """Generate fix candidates for a detected problem."""
        candidates = []
        ptype = problem["type"]

        if ptype == "hallucination":
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Model lacks grounding context",
                proposed_fix="Add retrieval-augmented generation with top_k=10",
                category="retrieval",
                estimated_impact=0.15,
                confidence=0.7,
            ))
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Prompt lacks grounding instructions",
                proposed_fix="Add 'Only answer from provided context' instruction to system prompt",
                category="prompt",
                estimated_impact=0.10,
                confidence=0.8,
            ))

        elif ptype == "low_quality":
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Model struggles with complex queries",
                proposed_fix="Implement query decomposition for multi-part questions",
                category="architecture",
                estimated_impact=0.12,
                confidence=0.6,
            ))
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Insufficient few-shot examples",
                proposed_fix="Add 3-5 few-shot examples per intent type",
                category="prompt",
                estimated_impact=0.08,
                confidence=0.75,
            ))

        elif ptype == "safety":
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Missing safety guardrails",
                proposed_fix="Add pre-processing and post-processing safety filters",
                category="safety",
                estimated_impact=0.20,
                confidence=0.9,
            ))

        elif ptype == "regression":
            candidates.append(OptimizationCandidate(
                problem=problem["description"],
                root_cause="Model version change introduced capability gap",
                proposed_fix="A/B test with fallback to previous model for failing intents",
                category="routing",
                estimated_impact=0.10,
                confidence=0.65,
            ))

        return candidates

    def _simulate_impact(
        self,
        candidate: OptimizationCandidate,
        clusters: list[Cluster],
        judgments: list[Judgment],
    ) -> None:
        """Simulate the impact of a proposed fix."""
        # Simulated impact based on category heuristics
        base_impact = candidate.estimated_impact
        confidence_factor = candidate.confidence

        # Add noise for realism
        simulated_impact = base_impact * (0.8 + confidence_factor * 0.4)

        candidate.simulated = True
        candidate.simulation_result = {
            "estimated_improvement": round(simulated_impact, 4),
            "confidence": round(confidence_factor, 3),
            "methodology": "heuristic_simulation",
            "note": "Actual impact requires A/B testing",
        }

    def get_recommendations(self) -> list[dict[str, Any]]:
        """Get top recommended optimizations."""
        return [c.to_dict() for c in self._candidates if c.recommended]

    def get_history(self) -> list[dict[str, Any]]:
        return self._history
