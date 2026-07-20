"""Integration tests for PostgreSQL database backend."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from logbench.models import Trace, TraceStatus


@pytest.mark.asyncio
async def test_database_initialize(storage):
    """Test that SQLite storage initializes properly."""
    assert storage is not None
    assert storage.count_traces() == 0


@pytest.mark.asyncio
async def test_database_full_lifecycle(storage):
    """Test full database lifecycle: ingest, cluster, judge, dataset."""
    # Ingest
    from logbench.ingestion.trace_loader import TraceLoader
    from logbench.config import AppConfig

    config = AppConfig()
    loader = TraceLoader(config, storage)

    raw = [
        {"trace_id": f"t{i}", "user_query": f"query {i}", "assistant_response": f"response {i}"}
        for i in range(10)
    ]
    count = loader.ingest_raw(raw)
    assert count == 10

    # Verify traces
    traces = storage.list_traces()
    assert len(traces) == 10

    # Cluster
    from logbench.embeddings.encoder import EmbeddingEncoder
    from logbench.clustering.cluster import ClusteringEngine
    from logbench.config import ClusterConfig

    encoder = EmbeddingEncoder(config.embedding)
    texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
    embeddings = encoder.encode(texts)

    engine = ClusteringEngine(ClusterConfig(algorithm="kmeans", n_clusters=3, use_umap=False))
    clusters = engine.cluster(traces, embeddings)

    for c in clusters:
        storage.save_cluster(c)

    stored_clusters = storage.list_clusters()
    assert len(stored_clusters) == 3

    # Judge
    from logbench.models import Judgment

    for c in stored_clusters:
        j = Judgment(cluster_id=c.cluster_id, label="test", difficulty="medium", quality=7)
        storage.save_judgment(j)

    judgments = storage.list_judgments()
    assert len(judgments) == 3

    # Dataset
    from logbench.datasets.generator import DatasetGenerator
    from logbench.config import DatasetConfig
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        gen_config = DatasetConfig(output_dir=tmpdir)
        generator = DatasetGenerator(gen_config)
        dataset = generator.generate(stored_clusters, judgments, traces)
        assert len(dataset.items) > 0
