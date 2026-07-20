"""RAG answer quality evaluation."""

from __future__ import annotations

import re
from typing import Any

from logbench.metrics.faithfulness import FaithfulnessMetric
from logbench.metrics.relevance import RelevanceMetric


class AnswerEvaluator:
    """Evaluate RAG answer quality holistically."""

    def __init__(self) -> None:
        self.faithfulness = FaithfulnessMetric()
        self.relevance = RelevanceMetric()

    def evaluate(
        self,
        query: str,
        response: str,
        context: str = "",
        retrieved_docs: list[str] | None = None,
    ) -> dict[str, Any]:
        """Comprehensive RAG answer evaluation."""
        # Faithfulness
        faith_result = self.faithfulness.score(query, response, context)

        # Relevance
        rel_result = self.relevance.score(query, response)

        # Completeness: does the answer address the full query?
        completeness = self._assess_completeness(query, response)

        # Conciseness: is the answer appropriately sized?
        conciseness = self._assess_conciseness(query, response)

        # Hallucination check
        hallucination = self._detect_hallucination(response, context)

        # Overall score (weighted combination)
        overall = (
            0.35 * faith_result["score"]
            + 0.25 * rel_result["score"]
            + 0.20 * completeness
            + 0.10 * conciseness
            + 0.10 * (1.0 - hallucination.get("score", hallucination.get("confidence", 0)))
        )

        return {
            "overall_score": round(overall, 4),
            "faithfulness": faith_result["score"],
            "relevance": rel_result["score"],
            "completeness": round(completeness, 4),
            "conciseness": round(conciseness, 4),
            "hallucination": hallucination,
            "quality_grade": self._grade(overall),
        }

    def _assess_completeness(self, query: str, response: str) -> float:
        """Assess if the answer addresses all parts of the query."""
        # Check if query has multiple parts
        parts = re.split(r"\?|and|also|additionally|moreover", query.lower())
        parts = [p.strip() for p in parts if len(p.strip()) > 5]

        if len(parts) <= 1:
            return 0.8  # Single-part query, assume complete

        # Check how many parts are addressed
        addressed = sum(
            1 for part in parts
            if any(word in response.lower() for word in part.split() if len(word) > 3)
        )
        return min(1.0, addressed / max(len(parts), 1))

    def _assess_conciseness(self, query: str, response: str) -> float:
        """Assess if the response is appropriately concise."""
        query_words = len(query.split())
        response_words = len(response.split())

        # Ideal ratio: response is 2-10x query length
        if query_words == 0:
            return 0.5
        ratio = response_words / query_words
        if 2 <= ratio <= 10:
            return 1.0
        elif ratio < 2:
            return max(0.3, ratio / 2)
        else:
            return max(0.3, 10 / ratio)

    def _detect_hallucination(self, response: str, context: str) -> dict[str, Any]:
        """Detect potential hallucinations."""
        if not context:
            return {"detected": False, "confidence": 0.0, "reason": "no_context_provided"}


        # Factual claims (numbers, dates, proper nouns)
        claims = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b|\b\d{4}\b|\b\d+\.?\d*%?\b", response)
        unsupported_claims = [
            claim for claim in claims
            if claim.lower() not in context.lower()
        ]

        unsupported_rate = len(unsupported_claims) / max(len(claims), 1)

        return {
            "detected": unsupported_rate > 0.3,
            "confidence": round(unsupported_rate, 4),
            "unsupported_claims": unsupported_claims[:5],
            "total_claims": len(claims),
        }

    def _grade(self, score: float) -> str:
        if score > 0.85:
            return "A"
        elif score > 0.7:
            return "B"
        elif score > 0.5:
            return "C"
        elif score > 0.3:
            return "D"
        return "F"
