"""RAG retrieval quality evaluation — Recall@K, Precision@K, MRR, NDCG."""

from __future__ import annotations

import math
from typing import Any


class RetrievalEvaluator:
    """Evaluate retrieval quality for RAG systems."""

    def evaluate(
        self,
        retrieved_docs: list[str],
        relevant_docs: list[str],
        k: int = 5,
    ) -> dict[str, Any]:
        """Compute retrieval metrics."""
        retrieved_at_k = retrieved_docs[:k]
        relevant_set = set(relevant_docs)

        # Recall@K
        relevant_retrieved = sum(1 for d in retrieved_at_k if d in relevant_set)
        recall_at_k = relevant_retrieved / max(len(relevant_docs), 1)

        # Precision@K
        precision_at_k = relevant_retrieved / max(len(retrieved_at_k), 1)

        # MRR (Mean Reciprocal Rank)
        mrr = 0.0
        for i, doc in enumerate(retrieved_at_k):
            if doc in relevant_set:
                mrr = 1.0 / (i + 1)
                break

        # NDCG@K
        dcg = sum(
            (1.0 / math.log2(i + 2)) if retrieved_at_k[i] in relevant_set else 0.0
            for i in range(len(retrieved_at_k))
        )
        ideal_dcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(relevant_docs), k)))
        ndcg = dcg / max(ideal_dcg, 0.001)

        # Hit rate
        hit = 1.0 if relevant_retrieved > 0 else 0.0

        return {
            "recall_at_k": round(recall_at_k, 4),
            "precision_at_k": round(precision_at_k, 4),
            "mrr": round(mrr, 4),
            "ndcg_at_k": round(ndcg, 4),
            "hit_rate": hit,
            "retrieved_count": len(retrieved_at_k),
            "relevant_count": len(relevant_docs),
            "k": k,
        }

    def batch_evaluate(
        self,
        results: list[dict[str, Any]],
        k: int = 5,
    ) -> dict[str, Any]:
        """Evaluate multiple retrieval results and compute averages."""
        metrics = []
        for r in results:
            m = self.evaluate(r["retrieved"], r["relevant"], k)
            metrics.append(m)

        if not metrics:
            return {"count": 0}

        avg = {
            metric: sum(m[metric] for m in metrics) / len(metrics)
            for metric in metrics[0]
            if isinstance(metrics[0][metric], (int, float))
        }
        avg["count"] = len(metrics)
        return avg
