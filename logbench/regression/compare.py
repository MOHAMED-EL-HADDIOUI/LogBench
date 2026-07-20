"""Regression comparison utilities."""

from __future__ import annotations

from logbench.models import RegressionResult


def format_regression_summary(result: RegressionResult) -> str:
    """Format a regression result as a human-readable string."""
    lines = [
        f"Regression: {result.model_b.model_name} vs {result.model_a.model_name}",
        "=" * 60,
        "",
        f"{'Metric':<25} {'Model A':>10} {'Model B':>10} {'Delta':>10}",
        "-" * 60,
    ]

    metrics = [
        ("Accuracy", result.model_a.accuracy, result.model_b.accuracy),
        ("Judge Score", result.model_a.judge_score, result.model_b.judge_score),
        ("Pass Rate", result.model_a.pass_rate, result.model_b.pass_rate),
        ("Hallucination %", result.model_a.hallucination_rate, result.model_b.hallucination_rate),
        ("Safety Failures", result.model_a.safety_failure_rate, result.model_b.safety_failure_rate),
        ("Avg Latency (ms)", result.model_a.avg_latency, result.model_b.avg_latency),
        ("Avg Cost ($)", result.model_a.avg_cost, result.model_b.avg_cost),
    ]

    for name, a, b in metrics:
        delta = b - a
        direction = "↑" if delta > 0 else "↓" if delta < 0 else "="
        lines.append(f"{name:<25} {a:>10.3f} {b:>10.3f} {delta:>+10.3f} {direction}")

    lines.extend([
        "",
        "-" * 60,
        f"Total evals: {result.model_a.total_evals}",
        "",
        result.summary,
    ])

    return "\n".join(lines)
