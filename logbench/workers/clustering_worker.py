"""Clustering background worker."""

from __future__ import annotations

import logging
from typing import Any

from logbench.clustering.cluster import ClusteringEngine
from logbench.clustering.edge_cases import EdgeCaseDetector
from logbench.config import AppConfig
from logbench.embeddings.encoder import EmbeddingEncoder
from logbench.models import TraceStatus
from logbench.storage.sqlite import SQLiteStorage
from logbench.workers.base import task

logger = logging.getLogger(__name__)


@task(max_retries=2)
async def cluster_task() -> dict[str, Any]:
    """Background task: cluster embedded traces and detect edge cases."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)

    traces = storage.list_traces(status=TraceStatus.CLEANED, limit=50000)
    if not traces:
        logger.info("No traces to cluster")
        return {"clusters": 0}

    # Generate embeddings
    encoder = EmbeddingEncoder(config.embedding)
    texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
    embeddings = encoder.encode(texts)

    # Cluster
    engine = ClusteringEngine(config.cluster)
    clusters = engine.cluster(traces, embeddings)

    # Detect edge cases
    detector = EdgeCaseDetector(min_cluster_size=config.cluster.min_cluster_size)
    clusters = detector.detect(clusters, traces, embeddings)

    # Save
    for c in clusters:
        storage.save_cluster(c)

    logger.info(
        "Clustering complete: %d clusters, %d edge cases",
        len(clusters),
        sum(1 for c in clusters if c.is_edge_case),
    )
    return {
        "clusters": len(clusters),
        "edge_cases": sum(1 for c in clusters if c.is_edge_case),
    }
