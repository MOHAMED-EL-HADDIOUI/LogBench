"""Benchmark report generator — produces publishable benchmark results."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class BenchmarkReport:
    """Generate structured benchmark reports from evaluation results."""

    def __init__(self) -> None:
        self._results: dict[str, Any] = {}

    def add_result(self, component: str, metrics: dict[str, Any]) -> None:
        """Add evaluation result for a component."""
        self._results[component] = metrics

    def generate(self, title: str = "LogBench Benchmark Report") -> dict[str, Any]:
        """Generate complete benchmark report."""
        report = {
            "title": title,
            "timestamp": datetime.now(UTC).isoformat(),
            "platform": "LogBench",
            "version": "1.0.0",
            "components": self._results,
            "summary": self._generate_summary(),
        }
        return report

    def _generate_summary(self) -> dict[str, Any]:
        """Generate summary from all component results."""
        grades = {}
        scores = {}

        for component, metrics in self._results.items():
            grade = metrics.get("grade", "N/A")
            grades[component] = grade

            # Extract primary score
            if "f1" in metrics:
                scores[component] = metrics["f1"]
            elif "purity" in metrics:
                scores[component] = metrics["purity"]
            elif "nmi" in metrics:
                scores[component] = metrics["nmi"]
            elif "precision" in metrics:
                scores[component] = metrics["precision"]
            elif "accuracy" in metrics:
                scores[component] = metrics["accuracy"]

        avg_score = sum(scores.values()) / max(len(scores), 1)
        grade_map = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
        avg_grade_num = sum(grade_map.get(g, 0) for g in grades.values()) / max(len(grades), 1)
        avg_grade = {v: k for k, v in grade_map.items()}[round(avg_grade_num)]

        return {
            "overall_grade": avg_grade,
            "overall_score": round(avg_score, 4),
            "component_grades": grades,
            "component_scores": {k: round(v, 4) for k, v in scores.items()},
        }

    def to_markdown(self, report: dict[str, Any] | None = None) -> str:
        """Format report as Markdown."""
        r = report or self.generate()
        summary = r.get("summary", {})

        lines = [
            f"# {r['title']}",
            f"*Generated: {r['timestamp']}*",
            f"*Platform: {r['platform']} v{r['version']}*",
            "",
            "## Overall Result",
            "",
            f"**Grade: {summary.get('overall_grade', 'N/A')}** "
            f"(score: {summary.get('overall_score', 0):.1%})",
            "",
            "## Component Results",
            "",
            "| Component | Grade | Score | Key Metric |",
            "|-----------|-------|-------|------------|",
        ]

        for component, metrics in r.get("components", {}).items():
            grade = metrics.get("grade", "N/A")
            score = summary.get("component_scores", {}).get(component, 0)
            key = self._key_metric(component, metrics)
            lines.append(f"| {component} | {grade} | {score:.1%} | {key} |")

        lines.extend([
            "",
            "## Detailed Results",
            "",
        ])

        for component, metrics in r.get("components", {}).items():
            lines.append(f"### {component}")
            lines.append("")
            for k, v in metrics.items():
                if k != "grade":
                    lines.append(f"- **{k}**: {v}")
            lines.append("")

        return "\n".join(lines)

    def _key_metric(self, component: str, metrics: dict[str, Any]) -> str:
        """Extract the most important metric for a component."""
        if component == "clustering":
            return f"NMI={metrics.get('nmi', 0):.2f}, Purity={metrics.get('purity', 0):.2f}"
        elif component == "judge":
            return f"F1={metrics.get('intent', {}).get('f1', 0):.2f}, κ={metrics.get('cohens_kappa', 0):.2f}"
        elif component == "synthetic":
            return f"Coverage={metrics.get('intent_coverage', 0):.0%}, Accept={metrics.get('acceptance_rate', 0):.0%}"
        elif component == "drift":
            return f"P={metrics.get('precision', 0):.2f}, R={metrics.get('recall', 0):.2f}"
        return ""

    def save(self, path: str | Path, report: dict[str, Any] | None = None) -> None:
        """Save report to file."""
        r = report or self.generate()
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(r, indent=2, default=str))
