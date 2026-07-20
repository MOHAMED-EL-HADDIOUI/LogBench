"""Markdown report generation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from logbench.models import Cluster, EvalDataset, Judgment, RegressionResult, Report


class MarkdownReporter:
    """Generate Markdown evaluation reports."""

    def __init__(self, output_dir: str = "reports") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        clusters: list[Cluster],
        judgments: list[Judgment],
        dataset: EvalDataset | None = None,
        regression: RegressionResult | None = None,
    ) -> Report:
        """Generate a full Markdown report."""
        judgment_map = {j.cluster_id: j for j in judgments}
        edge_clusters = [c for c in clusters if c.is_edge_case]

        # Compute stats
        total_traces = sum(c.size for c in clusters)
        labels = [judgment_map[c.cluster_id].label for c in clusters if c.cluster_id in judgment_map]
        unique_intents = len(set(labels))

        difficulty_dist: dict[str, int] = {}
        cluster_dist: dict[str, int] = {}
        for c in clusters:
            j = judgment_map.get(c.cluster_id)
            if j:
                difficulty_dist[j.difficulty] = difficulty_dist.get(j.difficulty, 0) + 1
                cluster_dist[j.label] = cluster_dist.get(j.label, 0) + 1

        avg_score = 0.0
        if judgments:
            avg_score = sum(j.quality for j in judgments) / len(judgments)

        hallucination_pct = 0.0
        if judgments:
            hallucination_pct = sum(1 for j in judgments if j.hallucination) / len(judgments)

        failure_rate = 0.0
        if judgments:
            failure_rate = sum(1 for j in judgments if j.failure_mode != "none") / len(judgments)

        report = Report(
            title="LogBench Evaluation Report",
            period=datetime.now().strftime("%Y-%m-%d"),
            total_traces=total_traces,
            unique_intents=unique_intents,
            total_clusters=len(clusters),
            edge_cases=len(edge_clusters),
            coverage=dataset.coverage if dataset else 0.0,
            avg_judge_score=avg_score,
            failure_rate=failure_rate,
            hallucination_pct=hallucination_pct,
            cluster_distribution=cluster_dist,
            difficulty_distribution=difficulty_dist,
        )

        # Build sections
        report.sections["summary"] = self._section_summary(report)
        report.sections["clusters"] = self._section_clusters(clusters, judgment_map)
        report.sections["edge_cases"] = self._section_edge_cases(edge_clusters, judgment_map)
        report.sections["difficulty"] = self._section_difficulty(difficulty_dist)

        if regression:
            report.regression_history = [regression]
            report.sections["regression"] = self._section_regression(regression)

        if dataset:
            report.sections["dataset"] = self._section_dataset(dataset)

        # Write to disk
        md_content = self._render_full(report)
        output_path = self.output_dir / f"report_{report.period}.md"
        output_path.write_text(md_content, encoding="utf-8")

        return report

    def _section_summary(self, report: Report) -> str:
        return (
            f"## Summary\n\n"
            f"| Metric | Value |\n"
            f"|--------|-------|\n"
            f"| Total Traces | {report.total_traces:,} |\n"
            f"| Unique Intents | {report.unique_intents} |\n"
            f"| Clusters | {report.total_clusters} |\n"
            f"| Edge Cases | {report.edge_cases} |\n"
            f"| Coverage | {report.coverage:.1%} |\n"
            f"| Avg Judge Score | {report.avg_judge_score:.1f}/10 |\n"
            f"| Failure Rate | {report.failure_rate:.1%} |\n"
            f"| Hallucination % | {report.hallucination_pct:.1%} |\n"
        )

    def _section_clusters(self, clusters: list[Cluster], judgment_map: dict) -> str:
        lines = ["## Cluster Distribution\n", "| Label | Size | Edge Case | Quality |", "|-------|------|-----------|---------|"]
        for c in sorted(clusters, key=lambda x: x.size, reverse=True)[:20]:
            j = judgment_map.get(c.cluster_id)
            label = j.label if j else "unknown"
            quality = str(j.quality) if j else "-"
            edge = "Yes" if c.is_edge_case else "No"
            lines.append(f"| {label} | {c.size} | {edge} | {quality} |")
        return "\n".join(lines)

    def _section_edge_cases(self, edge_clusters: list[Cluster], judgment_map: dict) -> str:
        if not edge_clusters:
            return "## Edge Cases\n\nNo edge cases detected.\n"
        lines = [
            "## Edge Cases\n",
            f"Detected **{len(edge_clusters)}** edge-case clusters:\n",
        ]
        for c in edge_clusters[:10]:
            j = judgment_map.get(c.cluster_id)
            types = ", ".join(t.value if hasattr(t, "value") else str(t) for t in c.edge_case_types)
            lines.append(f"- **Cluster {c.cluster_id}** ({c.size} traces): {types}")
            if j:
                lines.append(f"  - Label: {j.label}, Quality: {j.quality}/10")
            if c.representative_samples:
                lines.append(f"  - Sample: \"{c.representative_samples[0][:100]}\"")
        return "\n".join(lines)

    def _section_difficulty(self, dist: dict[str, int]) -> str:
        lines = ["## Difficulty Distribution\n", "| Difficulty | Count |", "|------------|-------|"]
        for d, count in sorted(dist.items()):
            lines.append(f"| {d} | {count} |")
        return "\n".join(lines)

    def _section_regression(self, regression: RegressionResult) -> str:
        lines = [
            "## Regression Analysis\n",
            f"**{regression.model_b.model_name}** vs **{regression.model_a.model_name}**\n",
            "| Metric | Model A | Model B | Delta |",
            "|--------|---------|---------|-------|",
        ]
        for metric, delta in regression.deltas.items():
            a_val = getattr(regression.model_a, metric, 0)
            b_val = getattr(regression.model_b, metric, 0)
            lines.append(f"| {metric} | {a_val:.3f} | {b_val:.3f} | {delta:+.3f} |")
        lines.append(f"\n**Summary:** {regression.summary}")
        return "\n".join(lines)

    def _section_dataset(self, dataset: EvalDataset) -> str:
        return (
            f"## Evaluation Dataset\n\n"
            f"- **Version:** {dataset.version}\n"
            f"- **Total Items:** {len(dataset.items)}\n"
            f"- **Total Clusters:** {dataset.total_clusters}\n"
            f"- **New Clusters:** {dataset.new_clusters}\n"
            f"- **Removed Clusters:** {dataset.removed_clusters}\n"
        )

    def _render_full(self, report: Report) -> str:
        """Render the full report as Markdown."""
        parts = [
            f"# {report.title}",
            f"*Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}*\n",
        ]
        for section in report.sections.values():
            parts.append(section)
        return "\n\n".join(parts) + "\n"
