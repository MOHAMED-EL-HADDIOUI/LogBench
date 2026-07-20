"""Chart generation for evaluation reports."""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from logbench.models import Cluster, Judgment, Report

logger = logging.getLogger(__name__)


class ChartGenerator:
    """Generate charts for evaluation reports."""

    def __init__(self, output_dir: str = "reports") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_all(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        report: Report,
    ) -> list[str]:
        """Generate all charts. Returns list of file paths."""
        paths = []
        paths.append(self._chart_cluster_distribution(clusters, judgments))
        paths.append(self._chart_difficulty_distribution(judgments))
        paths.append(self._chart_quality_scores(judgments))
        paths.append(self._chart_edge_cases(clusters))
        paths.append(self._chart_cluster_sizes(clusters))
        return [p for p in paths if p]

    def _chart_cluster_distribution(
        self, clusters: list[Cluster], judgments: list[Judgment]
    ) -> str:
        """Bar chart of cluster label distribution."""
        judgment_map = {j.cluster_id: j for j in judgments}
        labels = {}
        for c in clusters:
            j = judgment_map.get(c.cluster_id)
            label = j.label if j else "unknown"
            labels[label] = labels.get(label, 0) + c.size

        if not labels:
            return ""

        sorted_labels = sorted(labels.items(), key=lambda x: x[1], reverse=True)[:15]
        names = [l[0][:20] for l in sorted_labels]
        sizes = [l[1] for l in sorted_labels]

        fig, ax = plt.subplots(figsize=(12, 6))
        ax.barh(names, sizes, color="#4C72B0")
        ax.set_xlabel("Number of Traces")
        ax.set_title("Cluster Distribution")
        ax.invert_yaxis()
        plt.tight_layout()

        path = str(self.output_dir / "cluster_distribution.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        return path

    def _chart_difficulty_distribution(self, judgments: list[Judgment]) -> str:
        """Pie chart of difficulty distribution."""
        dist: dict[str, int] = {}
        for j in judgments:
            dist[j.difficulty] = dist.get(j.difficulty, 0) + 1

        if not dist:
            return ""

        fig, ax = plt.subplots(figsize=(8, 8))
        colors = {"easy": "#55A868", "medium": "#C44E52", "hard": "#DD8452", "expert": "#8172B3"}
        ax.pie(
            dist.values(),
            labels=dist.keys(),
            colors=[colors.get(k, "#999") for k in dist],
            autopct="%1.1f%%",
            startangle=90,
        )
        ax.set_title("Difficulty Distribution")
        plt.tight_layout()

        path = str(self.output_dir / "difficulty_distribution.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        return path

    def _chart_quality_scores(self, judgments: list[Judgment]) -> str:
        """Histogram of quality scores."""
        scores = [j.quality for j in judgments]
        if not scores:
            return ""

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.hist(scores, bins=range(1, 12), color="#4C72B0", edgecolor="white", alpha=0.8)
        ax.set_xlabel("Quality Score")
        ax.set_ylabel("Frequency")
        ax.set_title("Judge Quality Score Distribution")
        ax.set_xticks(range(1, 11))
        plt.tight_layout()

        path = str(self.output_dir / "quality_scores.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        return path

    def _chart_edge_cases(self, clusters: list[Cluster]) -> str:
        """Bar chart of edge case types."""
        type_counts: dict[str, int] = {}
        for c in clusters:
            for et in c.edge_case_types:
                name = et.value if hasattr(et, "value") else str(et)
                type_counts[name] = type_counts.get(name, 0) + 1

        if not type_counts:
            return ""

        fig, ax = plt.subplots(figsize=(10, 5))
        names = list(type_counts.keys())
        counts = list(type_counts.values())
        ax.bar(names, counts, color="#C44E52", edgecolor="white")
        ax.set_ylabel("Count")
        ax.set_title("Edge Case Types")
        plt.xticks(rotation=45, ha="right")
        plt.tight_layout()

        path = str(self.output_dir / "edge_cases.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        return path

    def _chart_cluster_sizes(self, clusters: list[Cluster]) -> str:
        """Histogram of cluster sizes."""
        sizes = [c.size for c in clusters]
        if not sizes:
            return ""

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.hist(sizes, bins=min(20, max(sizes) - min(sizes) + 1), color="#55A868", edgecolor="white")
        ax.set_xlabel("Cluster Size")
        ax.set_ylabel("Frequency")
        ax.set_title("Cluster Size Distribution")
        plt.tight_layout()

        path = str(self.output_dir / "cluster_sizes.png")
        fig.savefig(path, dpi=150)
        plt.close(fig)
        return path
