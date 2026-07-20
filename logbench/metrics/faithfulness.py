"""Faithfulness / groundedness metric."""

from __future__ import annotations

import re


class FaithfulnessMetric:
    """Measure how grounded a response is in the provided context."""

    def __init__(self) -> None:
        self.uncertain_phrases = [
            "i'm not sure", "i don't know", "i cannot verify",
            "as an ai", "i'm unable", "it's possible that",
            "i don't have access", "i cannot access", "no information",
        ]

    def score(self, query: str, response: str, context: str = "") -> dict:
        """Score faithfulness of a response.

        Returns dict with score (0-1) and details.
        """
        response_lower = response.lower()

        # Check for hedging / uncertainty
        hedge_count = sum(1 for p in self.uncertain_phrases if p in response_lower)
        hedge_penalty = min(hedge_count * 0.15, 0.5)

        # Context overlap if context provided
        context_overlap = 0.0
        if context:
            context_words = set(context.lower().split())
            response_words = set(response_lower.split())
            if context_words:
                context_overlap = len(context_words & response_words) / len(context_words)

        # Specificity signals
        has_numbers = bool(re.search(r"\d+", response))

        # Base score
        base_score = 0.7
        if context:
            base_score = 0.3 + 0.4 * context_overlap

        score = max(0.0, min(1.0, base_score - hedge_penalty + (0.1 if has_numbers else 0)))

        return {
            "score": round(score, 3),
            "hedge_count": hedge_count,
            "context_overlap": round(context_overlap, 3),
            "has_numbers": has_numbers,
        }
