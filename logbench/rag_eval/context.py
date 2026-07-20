"""RAG context quality evaluation."""

from __future__ import annotations

import re
from typing import Any


class ContextEvaluator:
    """Evaluate the quality of retrieved context for RAG."""

    def evaluate(
        self,
        context: str,
        query: str,
        response: str,
    ) -> dict[str, Any]:
        """Evaluate context utilization and relevance."""
        context_lower = context.lower()
        query_words = set(re.findall(r"\b[a-z]{3,}\b", query.lower()))
        response_words = set(re.findall(r"\b[a-z]{3,}\b", response.lower()))
        context_words = set(re.findall(r"\b[a-z]{3,}\b", context_lower))

        # Context utilization: how much of the context is used in the response
        context_used = len(response_words & context_words) / max(len(response_words), 1)

        # Context relevance: how relevant is context to query
        context_relevant = len(query_words & context_words) / max(len(query_words), 1)

        # Groundedness: how much of response comes from context
        grounded = len(response_words & context_words) / max(len(response_words), 1)

        # Unsupported claims: words in response not in context or query
        unsupported = response_words - context_words - query_words
        unsupported_rate = len(unsupported) / max(len(response_words), 1)

        # Context sufficiency
        has_enough = len(context_words) > len(query_words) * 2

        return {
            "context_utilization": round(context_used, 4),
            "context_relevance": round(context_relevant, 4),
            "groundedness": round(grounded, 4),
            "unsupported_rate": round(unsupported_rate, 4),
            "context_sufficient": has_enough,
            "context_length": len(context),
            "context_word_count": len(context_words),
        }
