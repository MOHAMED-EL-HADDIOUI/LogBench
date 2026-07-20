"""Answer relevance metric."""

from __future__ import annotations

import re


class RelevanceMetric:
    """Measure how relevant a response is to the query."""

    def __init__(self) -> None:
        self.stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "do", "does", "did", "will", "would", "could",
            "should", "may", "might", "shall", "can", "to", "of", "in", "for",
            "on", "with", "at", "by", "from", "as", "into", "through", "during",
            "before", "after", "above", "below", "between", "and", "but", "or",
            "not", "no", "nor", "so", "yet", "both", "either", "neither", "each",
            "i", "you", "he", "she", "it", "we", "they", "me", "him", "her",
            "us", "them", "my", "your", "his", "its", "our", "their", "this",
            "that", "these", "those", "what", "which", "who", "whom", "how",
        }

    def score(self, query: str, response: str) -> dict:
        """Score relevance of response to query."""
        query_words = self._extract_keywords(query)
        response_words = self._extract_keywords(response)

        if not query_words:
            return {"score": 0.5, "keyword_overlap": 0.0, "query_keywords": 0, "matched": 0}

        # Keyword overlap
        matched = query_words & response_words
        keyword_overlap = len(matched) / len(query_words) if query_words else 0

        # Length appropriateness
        query_len = len(query.split())
        resp_len = len(response.split())
        length_ratio = resp_len / max(query_len, 1)
        length_score = 1.0 if 1 < length_ratio < 50 else 0.5

        # Has direct answer signals
        direct_answer = bool(re.search(
            r"^(yes|no|here|to|you can|the answer|it depends|the best way)",
            response.lower().strip(),
        ))

        score = min(1.0, keyword_overlap * 0.6 + length_score * 0.2 + (0.2 if direct_answer else 0))

        return {
            "score": round(score, 3),
            "keyword_overlap": round(keyword_overlap, 3),
            "query_keywords": len(query_words),
            "matched": len(matched),
        }

    def _extract_keywords(self, text: str) -> set[str]:
        words = re.findall(r"\b[a-z]{3,}\b", text.lower())
        return {w for w in words if w not in self.stop_words}
