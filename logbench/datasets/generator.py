"""Generate versioned JSONL eval datasets from judged clusters."""

from __future__ import annotations

import logging

from logbench.config import DatasetConfig
from logbench.datasets.jsonl import write_jsonl
from logbench.datasets.versioning import DatasetVersioning
from logbench.models import (
    Cluster,
    EvalDataset,
    EvalItem,
    Judgment,
    Trace,
)

logger = logging.getLogger(__name__)


class DatasetGenerator:
    """Generate eval datasets from judged clusters."""

    def __init__(self, config: DatasetConfig) -> None:
        self.config = config
        self.versioning = DatasetVersioning(
            output_dir=config.output_dir,
            version_format=config.version_format,
        )

    def generate(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        traces: list[Trace],
    ) -> EvalDataset:
        """Generate a versioned eval dataset from judged clusters."""
        version = self.versioning.current_version()
        trace_map = {t.trace_id: t for t in traces}
        judgment_map = {j.cluster_id: j for j in judgments}

        items: list[EvalItem] = []
        for cluster in clusters:
            judgment = judgment_map.get(cluster.cluster_id)
            if not judgment:
                continue

            # Get member traces
            member_traces = [trace_map[tid] for tid in cluster.trace_ids if tid in trace_map]
            if not member_traces:
                continue

            # Sample from cluster
            sample_count = min(
                self.config.max_samples_per_cluster,
                max(self.config.min_samples_per_cluster, len(member_traces)),
            )
            sampled = member_traces[:sample_count]

            for i, trace in enumerate(sampled):
                item = EvalItem(
                    id=f"cluster_{cluster.cluster_id}_{i:03d}",
                    prompt=trace.user_query,
                    expected_behavior=trace.assistant_response[:500],
                    label=judgment.label,
                    difficulty=judgment.difficulty,
                    edge_case=cluster.is_edge_case,
                    version=version,
                    cluster_id=cluster.cluster_id,
                    source_trace_id=trace.trace_id,
                )
                items.append(item)

        # Compare with previous version
        prev_version = self.versioning.latest_version()
        new_clusters = 0
        removed_clusters = 0
        if prev_version and prev_version != version:
            prev_items = self._load_previous_items(prev_version)
            prev_cluster_ids = {item.cluster_id for item in prev_items}
            curr_cluster_ids = {item.cluster_id for item in items}
            new_clusters = len(curr_cluster_ids - prev_cluster_ids)
            removed_clusters = len(prev_cluster_ids - curr_cluster_ids)

        dataset = EvalDataset(
            version=version,
            items=items,
            total_clusters=len(clusters),
            new_clusters=new_clusters,
            removed_clusters=removed_clusters,
            coverage=min(1.0, len(items) / max(1, len(traces))),
        )

        # Write to disk
        version_path = self.versioning.create_version(version)
        write_jsonl(items, version_path / "eval_dataset.jsonl")

        logger.info(
            "Generated eval dataset v%s: %d items, %d clusters, %d new, %d removed",
            version,
            len(items),
            len(clusters),
            new_clusters,
            removed_clusters,
        )
        return dataset

    def _load_previous_items(self, version: str) -> list[EvalItem]:
        """Load items from a previous version for diffing."""
        from logbench.datasets.jsonl import read_jsonl

        path = self.versioning.version_path(version) / "eval_dataset.jsonl"
        if path.exists():
            return read_jsonl(path)
        return []
