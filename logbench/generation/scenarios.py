"""Scenario builder — generates comprehensive test scenarios from production patterns."""

from __future__ import annotations

import logging
from typing import Any

from logbench.models import EvalItem, Trace

logger = logging.getLogger(__name__)


class ScenarioBuilder:
    """Build comprehensive test scenarios from production trace patterns."""

    SCENARIO_TEMPLATES: dict[str, list[dict[str, Any]]] = {
        "recovery": [
            {"name": "password_reset", "variants": [
                "I forgot my password",
                "Can't login to my account",
                "Locked out after too many attempts",
                "Need to reset but email not arriving",
            ]},
            {"name": "account_recovery", "variants": [
                "Lost access to my email",
                "Account was hacked",
                "Need to verify identity",
            ]},
        ],
        "support": [
            {"name": "billing_issue", "variants": [
                "Charged twice for subscription",
                "Refund not received",
                "Invoice missing",
                "Unexpected charge",
            ]},
            {"name": "technical_issue", "variants": [
                "App crashes on startup",
                "Feature not working",
                "Error 500 on API",
                "Slow performance",
            ]},
        ],
        "information": [
            {"name": "how_to", "variants": [
                "How do I configure X?",
                "What are the steps to Y?",
                "Can you explain Z?",
            ]},
            {"name": "comparison", "variants": [
                "What's the difference between A and B?",
                "Which is better for X: A or B?",
                "Compare A vs B for use case Y",
            ]},
        ],
    }

    def build_scenarios(
        self,
        traces: list[Trace],
        existing_labels: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Build test scenarios from production trace patterns."""
        # Analyze trace patterns
        intent_patterns = self._extract_intent_patterns(traces)

        scenarios = []

        # Match to known templates
        for domain, templates in self.SCENARIO_TEMPLATES.items():
            for template in templates:
                matching_traces = self._find_matching_traces(traces, template["name"])
                scenarios.append({
                    "domain": domain,
                    "name": template["name"],
                    "variants": template["variants"],
                    "existing_traces": len(matching_traces),
                    "coverage": "good" if len(matching_traces) >= 5 else "needs_data",
                    "sample_queries": [t.user_query[:100] for t in matching_traces[:3]],
                })

        # Detect novel patterns not in templates
        for intent, count in intent_patterns.items():
            if not any(intent in s["name"] for s in scenarios):
                scenarios.append({
                    "domain": "detected",
                    "name": intent,
                    "variants": [],
                    "existing_traces": count,
                    "coverage": "new_pattern",
                    "sample_queries": [],
                })

        logger.info("Built %d scenarios from %d traces", len(scenarios), len(traces))
        return scenarios

    def generate_eval_items(
        self,
        scenarios: list[dict[str, Any]],
        traces: list[Trace],
        max_per_scenario: int = 5,
    ) -> list[EvalItem]:
        """Generate eval items from scenarios."""
        items = []

        for scenario in scenarios:
            # Use existing traces as base
            matching = [t for t in traces if scenario["name"].lower() in t.user_query.lower()]
            base_traces = matching[:max_per_scenario]

            for i, trace in enumerate(base_traces):
                items.append(EvalItem(
                    id=f"scenario_{scenario['name']}_{i:03d}",
                    prompt=trace.user_query,
                    expected_behavior=trace.assistant_response[:500],
                    label=scenario["name"],
                    difficulty=self._estimate_difficulty(trace),
                    edge_case=False,
                    version="scenario",
                ))

            # Generate from variants if few existing traces
            if len(base_traces) < max_per_scenario:
                for variant in scenario["variants"][: max_per_scenario - len(base_traces)]:
                    items.append(EvalItem(
                        id=f"scenario_{scenario['name']}_var_{hash(variant) % 10**6}",
                        prompt=variant,
                        expected_behavior=f"Handle '{variant}' appropriately",
                        label=scenario["name"],
                        difficulty="medium",
                        version="scenario",
                    ))

        return items

    def _extract_intent_patterns(self, traces: list[Trace]) -> dict[str, int]:
        """Extract common intent patterns from traces."""
        patterns: dict[str, int] = {}
        keywords = {
            "password": "password_reset",
            "login": "authentication",
            "billing": "billing",
            "refund": "billing",
            "error": "technical_support",
            "crash": "technical_support",
            "how to": "how_to",
            "what is": "information",
            "compare": "comparison",
            "delete": "account_management",
            "cancel": "account_management",
            "api": "developer",
            "code": "developer",
        }

        for trace in traces:
            query_lower = trace.user_query.lower()
            for keyword, intent in keywords.items():
                if keyword in query_lower:
                    patterns[intent] = patterns.get(intent, 0) + 1

        return patterns

    def _find_matching_traces(self, traces: list[Trace], pattern: str) -> list[Trace]:
        """Find traces matching a pattern."""
        return [
            t for t in traces
            if pattern.replace("_", " ") in t.user_query.lower()
        ]

    def _estimate_difficulty(self, trace: Trace) -> str:
        """Estimate query difficulty."""
        query_len = len(trace.user_query.split())
        has_context = len(trace.assistant_response) > 200
        if query_len > 30 or has_context:
            return "hard"
        elif query_len > 10:
            return "medium"
        return "easy"
