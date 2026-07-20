"""Edge case detection across clusters."""

from __future__ import annotations

import logging

import numpy as np

from logbench.models import Cluster, EdgeCaseType, Trace

logger = logging.getLogger(__name__)


class EdgeCaseDetector:
    """Identify edge-case clusters based on multiple signals."""

    def __init__(
        self,
        min_cluster_size: int = 5,
        latency_threshold_ms: float = 5000,
        long_prompt_tokens: int = 2000,
        short_prompt_tokens: int = 10,
    ) -> None:
        self.min_cluster_size = min_cluster_size
        self.latency_threshold = latency_threshold_ms
        self.long_prompt_tokens = long_prompt_tokens
        self.short_prompt_tokens = short_prompt_tokens

    def detect(
        self,
        clusters: list[Cluster],
        traces: list[Trace],
        embeddings: list[list[float]],
    ) -> list[Cluster]:
        """Annotate clusters with edge-case flags."""
        trace_map = {t.trace_id: t for t in traces}
        embedding_map = {t.trace_id: e for t, e in zip(traces, embeddings, strict=False)}

        # Compute global centroid for outlier detection
        all_embeddings = [e for e in embeddings if len(e) > 0]
        global_centroid = np.mean(all_embeddings, axis=0) if all_embeddings else None
        all_dists = (
            [float(np.linalg.norm(np.array(e) - global_centroid)) for e in all_embeddings]
            if global_centroid is not None
            else []
        )
        dist_threshold = float(np.percentile(all_dists, 95)) if all_dists else float("inf")

        for cluster in clusters:
            edge_types: list[EdgeCaseType] = []
            confidence_scores: list[float] = []

            # Small isolated cluster
            if cluster.size < self.min_cluster_size:
                edge_types.append(EdgeCaseType.SMALL_CLUSTER)
                confidence_scores.append(1.0 - cluster.size / self.min_cluster_size)

            # Analyze cluster members
            member_traces = [trace_map[tid] for tid in cluster.trace_ids if tid in trace_map]
            if not member_traces:
                continue

            # Negative feedback
            neg_feedback = sum(
                1
                for t in member_traces
                if t.feedback in ("thumbs_down", "negative", "1-star", "bad", "down")
            )
            if neg_feedback > len(member_traces) * 0.5 and len(member_traces) >= 2:
                edge_types.append(EdgeCaseType.NEGATIVE_FEEDBACK)
                confidence_scores.append(neg_feedback / len(member_traces))

            # High latency
            latencies = [t.latency for t in member_traces if t.latency > 0]
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                if avg_latency > self.latency_threshold:
                    edge_types.append(EdgeCaseType.HIGH_LATENCY)
                    confidence_scores.append(min(avg_latency / self.latency_threshold / 2, 1.0))

            # Tool failure detection
            tool_failures = sum(
                1
                for t in member_traces
                if "error" in t.assistant_response.lower()
                or "tool_error" in str(t.metadata).lower()
                or "failed" in t.assistant_response.lower()
            )
            if tool_failures > len(member_traces) * 0.3 and len(member_traces) >= 2:
                edge_types.append(EdgeCaseType.TOOL_FAILURE)
                confidence_scores.append(tool_failures / len(member_traces))

            # Hallucination signals
            hallucination_signals = sum(
                1
                for t in member_traces
                if "i don't know" in t.assistant_response.lower()
                or "not sure" in t.assistant_response.lower()
                or "as an ai" in t.assistant_response.lower()
                or "i cannot" in t.assistant_response.lower()
            )
            if hallucination_signals > len(member_traces) * 0.3 and len(member_traces) >= 2:
                edge_types.append(EdgeCaseType.HALLUCINATION)
                confidence_scores.append(hallucination_signals / len(member_traces))

            # Long prompts
            token_counts = [t.tokens for t in member_traces if t.tokens > 0]
            if token_counts and sum(token_counts) / len(token_counts) > self.long_prompt_tokens:
                edge_types.append(EdgeCaseType.LONG_PROMPT)
                confidence_scores.append(0.7)

            # Short prompts
            query_lengths = [len(t.user_query.split()) for t in member_traces]
            if query_lengths and sum(query_lengths) / len(query_lengths) < 3:
                edge_types.append(EdgeCaseType.SHORT_PROMPT)
                confidence_scores.append(0.6)

            # Outlier embeddings
            member_embeddings = [embedding_map[tid] for tid in cluster.trace_ids if tid in embedding_map]
            if member_embeddings and global_centroid is not None:
                centroid = np.mean(member_embeddings, axis=0)
                dist = float(np.linalg.norm(centroid - global_centroid))
                if dist > dist_threshold:
                    edge_types.append(EdgeCaseType.OUTLIER)
                    confidence_scores.append(min(dist / dist_threshold / 2, 1.0))

            # Rare intent (very small + distinct)
            if cluster.size <= 2 and len(edge_types) == 0:
                edge_types.append(EdgeCaseType.RARE_INTENT)
                confidence_scores.append(0.5)

            cluster.is_edge_case = len(edge_types) > 0
            cluster.edge_case_types = edge_types
            cluster.edge_case_confidence = (
                sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
            )

        edge_count = sum(1 for c in clusters if c.is_edge_case)
        logger.info("Detected %d edge-case clusters out of %d", edge_count, len(clusters))
        return clusters
