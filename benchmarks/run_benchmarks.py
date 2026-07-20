"""Run LogBench performance benchmarks and generate report."""

import json
import sys
from pathlib import Path

from logbench.benchmarks.suite import BenchmarkSuite


def main():
    trace_count = int(sys.argv[1]) if len(sys.argv) > 1 else 1000

    print(f"Running LogBench benchmarks ({trace_count} traces)...")
    print("=" * 60)

    suite = BenchmarkSuite()
    results = suite.run_all(trace_count)

    # Print results
    report = suite.format_report()
    print(report)

    # Save results
    output_dir = Path("benchmarks/results")
    output_dir.mkdir(parents=True, exist_ok=True)

    results_path = output_dir / "benchmark_results.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    report_path = output_dir / "benchmark_report.md"
    report_path.write_text(report)
    print(f"Report saved to {report_path}")

    # Check targets
    ing = results.get("ingestion", {})
    if not ing.get("target_met", False):
        print(f"\nWARNING: Ingestion throughput {ing.get('throughput_per_second', 0):.0f}/s "
              f"below target of 115/s (10M/day)")
        return 1

    print("\nAll benchmarks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
