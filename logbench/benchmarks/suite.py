"""Benchmark suite — measure ingestion, embedding, clustering, and search performance."""

from __future__ import annotations

import logging
import time
from datetime import UTC
from typing import Any

logger = logging.getLogger(__name__)


class BenchmarkSuite:
    """Run performance benchmarks against LogBench components."""

    def __init__(self) -> None:
        self._results: list[dict[str, Any]] = []

    def run_all(self, trace_count: int = 10000) -> dict[str, Any]:
        """Run the full benchmark suite."""
        logger.info("Starting benchmark suite with %d traces", trace_count)

        results = {}
        results["ingestion"] = self.benchmark_ingestion(trace_count)
        results["clustering"] = self.benchmark_clustering(min(trace_count, 1000))
        results["evaluation"] = self.benchmark_evaluation(min(trace_count, 100))

        self._results.append({
            "timestamp": time.time(),
            "trace_count": trace_count,
            "results": results,
        })

        return results

    def benchmark_ingestion(self, count: int) -> dict[str, Any]:
        """Benchmark trace ingestion throughput."""
        import json
        import tempfile
        from pathlib import Path

        # Generate test data
        traces = [
            {"trace_id": f"bench_{i}", "user_query": f"test query {i}", "assistant_response": f"response {i}"}
            for i in range(count)
        ]

        # Write to temp file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            for t in traces:
                f.write(json.dumps(t) + "\n")
            temp_path = f.name

        # Benchmark ingestion
        from logbench.config import AppConfig
        from logbench.ingestion.trace_loader import TraceLoader
        from logbench.storage.sqlite import SQLiteStorage

        config = AppConfig()
        config.storage.sqlite_path = ":memory:"
        storage = SQLiteStorage(":memory:")
        loader = TraceLoader(config, storage)

        start = time.time()
        ingested = loader.ingest(temp_path)
        elapsed = time.time() - start

        throughput = ingested / max(elapsed, 0.001)

        # Cleanup
        Path(temp_path).unlink(missing_ok=True)

        result = {
            "traces": ingested,
            "elapsed_seconds": round(elapsed, 3),
            "throughput_per_second": round(throughput, 1),
            "target": "10M traces/day",
            "target_met": throughput > 115,  # ~10M/86400
        }
        logger.info("Ingestion: %d traces in %.2fs (%.0f/s)", ingested, elapsed, throughput)
        return result

    def benchmark_clustering(self, count: int) -> dict[str, Any]:
        """Benchmark clustering performance."""
        import random

        random.seed(42)
        embeddings = [[random.random() for _ in range(384)] for _ in range(count)]

        from datetime import datetime

        from logbench.clustering.cluster import ClusteringEngine
        from logbench.config import ClusterConfig
        from logbench.models import Trace

        traces = [
            Trace(
                trace_id=f"b{i}", timestamp=datetime.now(UTC),
                user_query=f"query {i}", assistant_response=f"response {i}",
            )
            for i in range(count)
        ]

        config = ClusterConfig(algorithm="kmeans", n_clusters=min(10, count // 5), use_umap=False)
        engine = ClusteringEngine(config)

        start = time.time()
        clusters = engine.cluster(traces, embeddings)
        elapsed = time.time() - start

        result = {
            "traces": count,
            "clusters": len(clusters),
            "elapsed_seconds": round(elapsed, 3),
            "traces_per_second": round(count / max(elapsed, 0.001), 1),
        }
        logger.info("Clustering: %d traces → %d clusters in %.2fs", count, len(clusters), elapsed)
        return result

    def benchmark_evaluation(self, count: int) -> dict[str, Any]:
        """Benchmark evaluation throughput."""
        from logbench.metrics.faithfulness import FaithfulnessMetric
        from logbench.metrics.relevance import RelevanceMetric
        from logbench.metrics.toxicity import ToxicityMetric

        faith = FaithfulnessMetric()
        rel = RelevanceMetric()
        tox = ToxicityMetric()

        start = time.time()
        for i in range(count):
            faith.score("test query", "test response", "test context")
            rel.score("test query", "test response")
            tox.score("test response")
        elapsed = time.time() - start

        result = {
            "evaluations": count * 3,
            "elapsed_seconds": round(elapsed, 3),
            "evaluations_per_second": round(count * 3 / max(elapsed, 0.001), 1),
        }
        logger.info("Evaluation: %d metric calls in %.2fs", count * 3, elapsed)
        return result

    def format_report(self) -> str:
        """Format benchmark results as a report."""
        if not self._results:
            return "No benchmark results available."

        latest = self._results[-1]["results"]
        lines = [
            "# LogBench Performance Benchmark Report",
            "",
            "## Ingestion",
        ]

        ing = latest.get("ingestion", {})
        lines.extend([
            f"- Traces: {ing.get('traces', 0):,}",
            f"- Time: {ing.get('elapsed_seconds', 0)}s",
            f"- Throughput: {ing.get('throughput_per_second', 0):,.0f} traces/s",
            f"- Target (10M/day): {'MET' if ing.get('target_met') else 'NOT MET'}",
            "",
            "## Clustering",
        ])

        clust = latest.get("clustering", {})
        lines.extend([
            f"- Traces: {clust.get('traces', 0):,}",
            f"- Clusters: {clust.get('clusters', 0)}",
            f"- Time: {clust.get('elapsed_seconds', 0)}s",
            f"- Throughput: {clust.get('traces_per_second', 0):,.0f} traces/s",
            "",
            "## Evaluation",
        ])

        eval_ = latest.get("evaluation", {})
        lines.extend([
            f"- Metric calls: {eval_.get('evaluations', 0):,}",
            f"- Time: {eval_.get('elapsed_seconds', 0)}s",
            f"- Throughput: {eval_.get('evaluations_per_second', 0):,.0f} evals/s",
        ])

        return "\n".join(lines)
