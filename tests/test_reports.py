"""Tests for report generation."""

from logbench.reports.markdown import MarkdownReporter
from logbench.reports.html import HTMLReporter
from pathlib import Path


def test_markdown_reporter(tmp_dir, sample_clusters, sample_judgments):
    reporter = MarkdownReporter(output_dir=str(tmp_dir / "reports"))
    report = reporter.generate(sample_clusters, sample_judgments)
    assert report.title == "LogBench Evaluation Report"
    assert report.total_clusters == 4
    assert "summary" in report.sections

    md_path = tmp_dir / "reports" / f"report_{report.period}.md"
    assert md_path.exists()
    content = md_path.read_text()
    assert "# LogBench Evaluation Report" in content


def test_html_reporter(tmp_dir, sample_clusters, sample_judgments):
    md_reporter = MarkdownReporter(output_dir=str(tmp_dir / "reports"))
    report = md_reporter.generate(sample_clusters, sample_judgments)

    html_reporter = HTMLReporter(output_dir=str(tmp_dir / "reports"))
    path = html_reporter.generate(report)
    assert Path(path).exists()
    content = Path(path).read_text()
    assert "LogBench" in content
    assert "<html>" in content


def test_markdown_report_with_regression(tmp_dir, sample_clusters, sample_judgments):
    from logbench.models import ModelResult, RegressionResult

    a = ModelResult(model_name="A", accuracy=0.8)
    b = ModelResult(model_name="B", accuracy=0.9)
    regression = RegressionResult(model_a=a, model_b=b, deltas={"accuracy": 0.1})

    reporter = MarkdownReporter(output_dir=str(tmp_dir / "reports"))
    report = reporter.generate(sample_clusters, sample_judgments, regression=regression)
    assert "regression" in report.sections
    assert len(report.regression_history) == 1
