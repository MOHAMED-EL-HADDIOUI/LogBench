"""Typer CLI for LogBench."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from logbench.config import load_config

app = typer.Typer(
    name="logbench",
    help="LogBench — Production-driven LLM evaluation generator",
    add_completion=False,
)
console = Console()


@app.command()
def ingest(
    file_path: str = typer.Argument(..., help="Path to JSONL log file"),
    adapter: str | None = typer.Option(None, help="Log adapter (openai, langsmith, helicone, langfuse, phoenix)"),
    anonymize: bool = typer.Option(True, help="Anonymize PII"),
) -> None:
    """Ingest production traces from a JSONL file."""
    config = load_config()
    from logbench.ingestion.trace_loader import TraceLoader
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    loader = TraceLoader(config, storage)

    console.print(f"[bold blue]Ingesting traces from {file_path}...[/]")
    count = loader.ingest(file_path, adapter=adapter, anonymize=anonymize)
    console.print(f"[bold green]Ingested {count} new traces[/]")
    console.print(f"Total traces in database: {storage.count_traces()}")


@app.command()
def cluster(
    algorithm: str | None = typer.Option(None, help="Clustering algorithm (kmeans, hdbscan, agglomerative)"),
    min_size: int = typer.Option(5, help="Minimum cluster size"),
) -> None:
    """Cluster embedded traces."""
    config = load_config()
    from logbench.clustering.cluster import ClusteringEngine
    from logbench.clustering.edge_cases import EdgeCaseDetector
    from logbench.embeddings.encoder import EmbeddingEncoder
    from logbench.models import TraceStatus
    from logbench.storage.sqlite import SQLiteStorage

    if algorithm:
        config.cluster.algorithm = algorithm  # type: ignore
    config.cluster.min_cluster_size = min_size

    storage = SQLiteStorage(config.storage.sqlite_path)
    traces = storage.list_traces(status=TraceStatus.CLEANED, limit=50000)

    if not traces:
        console.print("[bold red]No cleaned traces found. Run 'logbench ingest' first.[/]")
        raise typer.Exit(1)

    console.print(f"[bold blue]Encoding {len(traces)} traces...[/]")
    encoder = EmbeddingEncoder(config.embedding)
    texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
    embeddings = encoder.encode(texts)

    console.print(f"[bold blue]Clustering with {config.cluster.algorithm}...[/]")
    engine = ClusteringEngine(config.cluster)
    clusters = engine.cluster(traces, embeddings)

    console.print("[bold blue]Detecting edge cases...[/]")
    detector = EdgeCaseDetector(min_cluster_size=config.cluster.min_cluster_size)
    clusters = detector.detect(clusters, traces, embeddings)

    for c in clusters:
        storage.save_cluster(c)

    table = Table(title="Clustering Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Total Clusters", str(len(clusters)))
    table.add_row("Edge Cases", str(sum(1 for c in clusters if c.is_edge_case)))
    table.add_row("Total Traces", str(sum(c.size for c in clusters)))
    table.add_row("Algorithm", config.cluster.algorithm)
    console.print(table)


@app.command()
def judge(
    provider: str | None = typer.Option(None, help="LLM provider (openai, claude, gemini, deepseek, local)"),
    model: str | None = typer.Option(None, help="Model name"),
    spot_rate: float = typer.Option(0.05, help="Spot check sampling rate"),
) -> None:
    """Run LLM-as-Judge on clusters."""
    config = load_config()
    from logbench.judge.llm_judge import LLMJudge
    from logbench.storage.sqlite import SQLiteStorage

    if provider:
        config.judge.provider = provider  # type: ignore
    if model:
        config.judge.model = model
    config.judge.spot_check_rate = spot_rate

    storage = SQLiteStorage(config.storage.sqlite_path)
    clusters = storage.list_clusters()
    traces = storage.list_traces(limit=50000)

    if not clusters:
        console.print("[bold red]No clusters found. Run 'logbench cluster' first.[/]")
        raise typer.Exit(1)

    console.print(f"[bold blue]Judging {len(clusters)} clusters with {config.judge.provider}...[/]")
    judge = LLMJudge(config.judge)
    judgments = judge.judge_clusters(clusters, traces)

    for j in judgments:
        storage.save_judgment(j)

    table = Table(title="Judging Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Clusters Judged", str(len(judgments)))
    table.add_row("Hallucinations", str(sum(1 for j in judgments if j.hallucination)))
    table.add_row("Edge Cases", str(sum(1 for j in judgments if j.edge_case)))
    table.add_row("Avg Quality", f"{sum(j.quality for j in judgments) / max(len(judgments), 1):.1f}")
    console.print(table)


@app.command()
def generate() -> None:
    """Generate a versioned eval dataset."""
    config = load_config()
    from logbench.datasets.generator import DatasetGenerator
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    clusters = storage.list_clusters()
    traces = storage.list_traces(limit=50000)

    judgments = []
    for c in clusters:
        j = storage.get_judgment(c.cluster_id)
        if j:
            judgments.append(j)

    if not clusters or not judgments:
        console.print("[bold red]No judged clusters found. Run ingest → cluster → judge first.[/]")
        raise typer.Exit(1)

    console.print("[bold blue]Generating eval dataset...[/]")
    generator = DatasetGenerator(config.dataset)
    dataset = generator.generate(clusters, judgments, traces)
    storage.save_eval_dataset(dataset)

    console.print(f"[bold green]Generated dataset v{dataset.version}[/]")
    console.print(f"  Items: {len(dataset.items)}")
    console.print(f"  Clusters: {dataset.total_clusters}")
    console.print(f"  New: {dataset.new_clusters}, Removed: {dataset.removed_clusters}")
    console.print(f"  Coverage: {dataset.coverage:.1%}")


@app.command()
def evaluate(
    model_a: str = typer.Argument(..., help="Baseline model name"),
    model_b: str = typer.Argument(..., help="New model name"),
) -> None:
    """Run regression test between two models."""
    config = load_config()
    from logbench.datasets.jsonl import read_jsonl
    from logbench.datasets.versioning import DatasetVersioning
    from logbench.regression.evaluator import RegressionEvaluator
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    versioning = DatasetVersioning(config.dataset.output_dir)
    latest = versioning.latest_version()

    if not latest:
        console.print("[bold red]No eval datasets found. Run 'logbench generate' first.[/]")
        raise typer.Exit(1)

    items_path = versioning.version_path(latest) / "eval_dataset.jsonl"
    items = read_jsonl(items_path)

    console.print(f"[bold blue]Evaluating {model_a} vs {model_b} ({len(items)} items)...[/]")
    evaluator = RegressionEvaluator(config, storage)
    result = evaluator.run_regression(model_a, model_b, items)

    from logbench.regression.compare import format_regression_summary

    console.print(format_regression_summary(result))


@app.command()
def report(
    format: str = typer.Option("all", help="Report format (markdown, html, json, all)"),
    charts: bool = typer.Option(True, help="Generate charts"),
) -> None:
    """Generate evaluation report."""
    config = load_config()
    from logbench.reports.html import HTMLReporter
    from logbench.reports.markdown import MarkdownReporter
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    clusters = storage.list_clusters()

    judgments = []
    for c in clusters:
        j = storage.get_judgment(c.cluster_id)
        if j:
            judgments.append(j)

    console.print("[bold blue]Generating report...[/]")
    reporter = MarkdownReporter(config.report.output_dir)
    report_obj = reporter.generate(clusters, judgments)

    chart_paths = []
    if charts:
        from logbench.reports.charts import ChartGenerator

        chart_gen = ChartGenerator(config.report.output_dir)
        chart_paths = chart_gen.generate_all(clusters, judgments, report_obj)

    if format in ("html", "all"):
        html_reporter = HTMLReporter(config.report.output_dir)
        html_path = html_reporter.generate(report_obj, chart_paths)
        console.print(f"[bold green]HTML report: {html_path}[/]")

    if format in ("markdown", "all"):
        md_path = Path(config.report.output_dir) / f"report_{report_obj.period}.md"
        console.print(f"[bold green]Markdown report: {md_path}[/]")

    console.print(f"[bold green]Report generated for {report_obj.period}[/]")


@app.command()
def weekly() -> None:
    """Run the full weekly pipeline: ingest → cluster → judge → generate → report."""
    console.print("[bold blue]Running weekly LogBench pipeline...[/]")
    console.print()

    # Step 1: Check for new data
    config = load_config()
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    total = storage.count_traces()
    console.print(f"[dim]Database has {total} traces[/]")

    if total == 0:
        console.print("[bold yellow]No traces in database. Ingest logs first with 'logbench ingest'.[/]")
        return

    # Step 2: Cluster
    console.print("\n[bold]Step 1/4: Clustering...[/]")
    typer.echo("")  # Just invoke the clustering logic inline
    from logbench.clustering.cluster import ClusteringEngine
    from logbench.clustering.edge_cases import EdgeCaseDetector
    from logbench.embeddings.encoder import EmbeddingEncoder
    from logbench.models import TraceStatus

    traces = storage.list_traces(status=TraceStatus.CLEANED, limit=50000)
    encoder = EmbeddingEncoder(config.embedding)
    texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
    embeddings = encoder.encode(texts)

    engine = ClusteringEngine(config.cluster)
    clusters = engine.cluster(traces, embeddings)
    detector = EdgeCaseDetector(min_cluster_size=config.cluster.min_cluster_size)
    clusters = detector.detect(clusters, traces, embeddings)
    for c in clusters:
        storage.save_cluster(c)
    console.print(f"  Created {len(clusters)} clusters, {sum(1 for c in clusters if c.is_edge_case)} edge cases")

    # Step 3: Judge
    console.print("\n[bold]Step 2/4: Judging...[/]")
    from logbench.judge.llm_judge import LLMJudge

    judge = LLMJudge(config.judge)
    judgments = judge.judge_clusters(clusters, traces)
    for j in judgments:
        storage.save_judgment(j)
    console.print(f"  Judged {len(judgments)} clusters")

    # Step 4: Generate dataset
    console.print("\n[bold]Step 3/4: Generating dataset...[/]")
    from logbench.datasets.generator import DatasetGenerator

    generator = DatasetGenerator(config.dataset)
    dataset = generator.generate(clusters, judgments, traces)
    storage.save_eval_dataset(dataset)
    console.print(f"  Generated v{dataset.version}: {len(dataset.items)} items")

    # Step 5: Report
    console.print("\n[bold]Step 4/4: Generating report...[/]")
    from logbench.reports.charts import ChartGenerator
    from logbench.reports.markdown import MarkdownReporter

    reporter = MarkdownReporter(config.report.output_dir)
    report_obj = reporter.generate(clusters, judgments, dataset)
    chart_gen = ChartGenerator(config.report.output_dir)
    chart_gen.generate_all(clusters, judgments, report_obj)

    console.print("\n[bold green]Weekly pipeline complete![/]")
    console.print(f"  Dataset: {dataset.version} ({len(dataset.items)} items)")
    console.print(f"  Report: {config.report.output_dir}/report_{report_obj.period}.md")


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Host"),
    port: int = typer.Option(8000, help="Port"),
) -> None:
    """Start the LogBench API server."""
    import os

    import uvicorn

    auth_enabled = os.environ.get("LOGBENCH_AUTH_ENABLED", "0").lower() in {"1", "true", "yes"}
    if not auth_enabled:
        console.print(
            "[bold yellow]WARNING: running WITHOUT authentication. "
            "Set LOGBENCH_AUTH_ENABLED=1 (and LOGBENCH_JWT_SECRET, LOGBENCH_ADMIN_PASSWORD) "
            "before exposing this server outside localhost.[/]"
        )
    console.print(f"[bold blue]Starting LogBench API on {host}:{port}...[/]")
    uvicorn.run("logbench.api.server:create_app", host=host, port=port, factory=True)


@app.command()
def status() -> None:
    """Show LogBench status dashboard."""
    config = load_config()
    from logbench.datasets.versioning import DatasetVersioning
    from logbench.storage.sqlite import SQLiteStorage

    storage = SQLiteStorage(config.storage.sqlite_path)
    versioning = DatasetVersioning(config.dataset.output_dir)
    versions = versioning.list_versions()

    table = Table(title="LogBench Status")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Traces", str(storage.count_traces()))
    table.add_row("Clusters", str(len(storage.list_clusters())))
    table.add_row("Edge Cases", str(sum(1 for c in storage.list_clusters() if c.is_edge_case)))
    table.add_row("Eval Versions", str(len(versions)))
    if versions:
        table.add_row("Latest Version", versions[-1])
    table.add_row("DB Path", config.storage.sqlite_path)

    console.print(table)


@app.command()
def demo() -> None:
    """Run the five-minute demo — from sample data to published report."""
    from logbench.commands.demo import run_demo

    run_demo()


@app.command()
def benchmark(
    traces: int = typer.Option(1000, help="Number of traces for benchmark"),
) -> None:
    """Run performance benchmarks."""
    from logbench.benchmarks.suite import BenchmarkSuite

    console.print(f"[bold blue]Running benchmarks ({traces} traces)...[/]")
    suite = BenchmarkSuite()
    suite.run_all(traces)
    report = suite.format_report()
    console.print(report)


@app.command()
def certify() -> None:
    """Run security certification suite."""
    from logbench.security_cert.certifier import SecurityCertifier

    console.print("[bold blue]Running security certification...[/]")
    certifier = SecurityCertifier()
    result = certifier.run_full_certification()
    report = certifier.generate_report()
    console.print(report)
    console.print(f"\n[bold]Score: {result['overall_score']}/100 ({result['grade']})[/]")
    console.print(f"Status: {'[green]PASSED[/]' if result['passed'] else '[red]FAILED[/]'}")


if __name__ == "__main__":
    app()
