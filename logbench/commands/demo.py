"""LogBench demo command — five-minute walkthrough."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

console = Console()


def run_demo() -> None:
    """Run the LogBench demo — from sample data to published report."""
    console.print(Panel.fit(
        "[bold cyan]LogBench Demo[/]\n"
        "Five-minute walkthrough: trace ingestion → clustering → judging → evaluation → report",
        border_style="cyan",
    ))

    start_time = time.time()

    # Use manual temp dir to avoid Windows SQLite locking issues
    tmpdir = tempfile.mkdtemp()
    db_path = str(Path(tmpdir) / "demo.db")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            # Step 1: Load sample data
            task = progress.add_task("Loading sample traces...", total=None)
            sample_path = _create_sample_data()
            progress.update(task, description="[green]✓ Imported sample traces[/]")

            # Step 2: Ingest
            task = progress.add_task("Ingesting traces...", total=None)
            from logbench.config import AppConfig
            from logbench.ingestion.trace_loader import TraceLoader
            from logbench.storage.sqlite import SQLiteStorage

            config = AppConfig()
            config.storage.sqlite_path = db_path
            storage = SQLiteStorage(db_path)
            loader = TraceLoader(config, storage)
            count = loader.ingest(sample_path)
            progress.update(task, description=f"[green]✓ Ingested {count} traces[/]")

            # Step 3: Cluster
            task = progress.add_task("Clustering interactions...", total=None)
            from logbench.clustering.cluster import ClusteringEngine
            from logbench.clustering.edge_cases import EdgeCaseDetector
            from logbench.embeddings.encoder import EmbeddingEncoder
            from logbench.models import TraceStatus

            traces = storage.list_traces(status=TraceStatus.CLEANED, limit=5000)
            encoder = EmbeddingEncoder(config.embedding)
            texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
            embeddings = encoder.encode(texts)

            engine = ClusteringEngine(config.cluster)
            clusters = engine.cluster(traces, embeddings)
            detector = EdgeCaseDetector(min_cluster_size=config.cluster.min_cluster_size)
            clusters = detector.detect(clusters, traces, embeddings)
            for c in clusters:
                storage.save_cluster(c)
            edge_count = sum(1 for c in clusters if c.is_edge_case)
            progress.update(task, description=f"[green]✓ Created {len(clusters)} clusters, {edge_count} edge cases[/]")

            # Step 4: Judge (simulated — no API key needed)
            task = progress.add_task("Running judge (simulated)...", total=None)
            import random

            from logbench.models import Judgment

            random.seed(42)
            for c in clusters:
                judgment = Judgment(
                    cluster_id=c.cluster_id,
                    label=f"intent_{c.cluster_id}",
                    difficulty=random.choice(["easy", "medium", "hard"]),
                    quality=random.randint(6, 9),
                    hallucination=random.random() < 0.1,
                    safety_concern=False,
                    edge_case=c.is_edge_case,
                )
                storage.save_judgment(judgment)
            progress.update(task, description=f"[green]✓ Judged {len(clusters)} clusters[/]")

            # Step 5: Generate dataset
            task = progress.add_task("Generating evaluation dataset...", total=None)
            from logbench.datasets.generator import DatasetGenerator

            judgments = [storage.get_judgment(c.cluster_id) for c in clusters]
            judgments = [j for j in judgments if j]

            eval_dir = os.path.join(tmpdir, "evals")
            os.makedirs(eval_dir, exist_ok=True)
            config.dataset.output_dir = eval_dir
            generator = DatasetGenerator(config.dataset)
            dataset = generator.generate(clusters, judgments, traces)
            progress.update(task, description=f"[green]✓ Generated v{dataset.version}: {len(dataset.items)} items[/]")

            # Step 6: Generate report
            task = progress.add_task("Generating report...", total=None)
            from logbench.reports.charts import ChartGenerator
            from logbench.reports.markdown import MarkdownReporter

            report_dir = os.path.join(tmpdir, "reports")
            os.makedirs(report_dir, exist_ok=True)
            config.report.output_dir = report_dir
            reporter = MarkdownReporter(report_dir)
            report_obj = reporter.generate(clusters, judgments, dataset)
            chart_gen = ChartGenerator(report_dir)
            chart_paths = chart_gen.generate_all(clusters, judgments, report_obj)

            # Print summary
            elapsed = time.time() - start_time

            table = Table(title="Demo Complete", border_style="green")
            table.add_column("Metric", style="cyan")
            table.add_column("Value", style="green")
            table.add_row("Traces Ingested", str(count))
            table.add_row("Clusters", str(len(clusters)))
            table.add_row("Edge Cases", str(edge_count))
            table.add_row("Judgments", str(len(judgments)))
            table.add_row("Eval Items", str(len(dataset.items)))
            table.add_row("Dataset Version", dataset.version)
            table.add_row("Charts Generated", str(len(chart_paths)))
            table.add_row("Time", f"{elapsed:.1f}s")

            progress.update(task, description="[green]✓ Report generated[/]")

        console.print()
        console.print(table)
        console.print()
        console.print(f"[bold green]Report:[/] {report_dir}/report_{report_obj.period}.md")
        console.print(f"[bold green]Charts:[/] {len(chart_paths)} files in {report_dir}/")
        console.print()
        console.print("[dim]To run with a real LLM judge:[/]")
        console.print("  logbench ingest <your_traces.jsonl>")
        console.print("  logbench cluster")
        console.print("  logbench judge")
        console.print("  logbench generate")
        console.print("  logbench report")

    finally:
        # Cleanup with retry for Windows file locks
        try:
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass


def _create_sample_data() -> str:
    """Create sample trace data for the demo."""
    traces = [
        {"trace_id": "demo_001", "user_query": "How do I reset my password?", "assistant_response": "Go to Settings > Security > Change Password.", "model": "gpt-4o-mini", "latency": 245, "tokens": 128},
        {"trace_id": "demo_002", "user_query": "I forgot my password and can't login", "assistant_response": "Click 'Forgot Password' on the login page and enter your email.", "model": "gpt-4o-mini", "latency": 312, "tokens": 156},
        {"trace_id": "demo_003", "user_query": "What's the weather in Tokyo?", "assistant_response": "I don't have access to real-time weather data. Check weather.com.", "model": "gpt-4o-mini", "latency": 189, "tokens": 98},
        {"trace_id": "demo_004", "user_query": "Explain quantum computing", "assistant_response": "Quantum computing uses qubits that can be 0 and 1 simultaneously.", "model": "gpt-4o", "latency": 456, "tokens": 245},
        {"trace_id": "demo_005", "user_query": "Write a Python sort function", "assistant_response": "def sort_list(lst): return sorted(lst)", "model": "gpt-4o-mini", "latency": 178, "tokens": 112},
        {"trace_id": "demo_006", "user_query": "My API returns 500 error", "assistant_response": "Check server logs and database connection.", "model": "gpt-4o", "latency": 523, "tokens": 189},
        {"trace_id": "demo_007", "user_query": "How to integrate Stripe?", "assistant_response": "Install SDK, get keys, create payment intent, use Stripe.js.", "model": "gpt-4o", "latency": 678, "tokens": 234},
        {"trace_id": "demo_008", "user_query": "Docker vs VMs?", "assistant_response": "Containers share host OS, VMs include full OS.", "model": "gpt-4o", "latency": 412, "tokens": 198},
        {"trace_id": "demo_009", "user_query": "Generate an image", "assistant_response": "I can't generate images. Try DALL-E or Midjourney.", "model": "gpt-4o-mini", "latency": 198, "tokens": 78},
        {"trace_id": "demo_010", "user_query": "App crashes on settings page", "assistant_response": "Check console errors, verify component exists.", "model": "gpt-4o", "latency": 534, "tokens": 167},
        {"trace_id": "demo_011", "user_query": "REST API best practices?", "assistant_response": "Use nouns, HTTP methods, versioning, status codes.", "model": "gpt-4o", "latency": 567, "tokens": 213},
        {"trace_id": "demo_012", "user_query": "hello", "assistant_response": "Hello! How can I help?", "model": "gpt-4o-mini", "latency": 89, "tokens": 12},
        {"trace_id": "demo_013", "user_query": "Reset password again, already tried", "assistant_response": "Check spam, try different email, contact support.", "model": "gpt-4o", "latency": 345, "tokens": 167},
        {"trace_id": "demo_014", "user_query": "Email regex in Python", "assistant_response": "Use email-validator library for production.", "model": "gpt-4o-mini", "latency": 234, "tokens": 112},
        {"trace_id": "demo_015", "user_query": "SQL vs NoSQL?", "assistant_response": "SQL for structured data, NoSQL for flexibility.", "model": "gpt-4o", "latency": 389, "tokens": 189},
    ]

    with tempfile.NamedTemporaryFile(delete=False, suffix=".jsonl", mode="w") as f:
        path = Path(f.name)
        for t in traces:
            f.write(json.dumps(t) + "\n")
    return str(path)
