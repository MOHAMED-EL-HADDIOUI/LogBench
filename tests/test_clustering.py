"""Tests for clustering engine and edge case detection."""

from logbench.clustering.cluster import ClusteringEngine
from logbench.clustering.edge_cases import EdgeCaseDetector
from logbench.config import ClusterConfig


def test_cluster_engine_basic(sample_traces, sample_embeddings):
    config = ClusterConfig(algorithm="kmeans", n_clusters=2, use_umap=False)
    engine = ClusteringEngine(config)
    clusters = engine.cluster(sample_traces, sample_embeddings)
    assert len(clusters) > 0
    total_size = sum(c.size for c in clusters)
    assert total_size == len(sample_traces)


def test_cluster_engine_hdbscan(sample_traces, sample_embeddings):
    config = ClusterConfig(algorithm="hdbscan", min_cluster_size=2, use_umap=False)
    engine = ClusteringEngine(config)
    clusters = engine.cluster(sample_traces, sample_embeddings)
    assert len(clusters) > 0


def test_cluster_engine_agglomerative(sample_traces, sample_embeddings):
    config = ClusterConfig(algorithm="agglomerative", n_clusters=3, use_umap=False)
    engine = ClusteringEngine(config)
    clusters = engine.cluster(sample_traces, sample_embeddings)
    assert len(clusters) == 3


def test_cluster_single_trace():
    from logbench.models import Trace
    from datetime import datetime, timezone

    traces = [Trace(
        trace_id="t1",
        timestamp=datetime.now(timezone.utc),
        user_query="hello",
        assistant_response="hi",
    )]
    embeddings = [[0.1] * 384]

    config = ClusterConfig(algorithm="kmeans", use_umap=False)
    engine = ClusteringEngine(config)
    clusters = engine.cluster(traces, embeddings)
    assert len(clusters) == 1
    assert clusters[0].size == 1


def test_edge_case_detector_small_clusters(sample_clusters, sample_traces, sample_embeddings):
    detector = EdgeCaseDetector(min_cluster_size=3)
    clusters = detector.detect(sample_clusters, sample_traces, sample_embeddings)
    small_clusters = [c for c in clusters if c.is_edge_case]
    assert len(small_clusters) > 0


def test_edge_case_detector_no_crash(sample_clusters, sample_traces, sample_embeddings):
    detector = EdgeCaseDetector(min_cluster_size=2)
    clusters = detector.detect(sample_clusters, sample_traces, sample_embeddings)
    assert all(isinstance(c.is_edge_case, bool) for c in clusters)


def test_edge_case_detector_empty():
    detector = EdgeCaseDetector()
    clusters = detector.detect([], [], [])
    assert clusters == []
