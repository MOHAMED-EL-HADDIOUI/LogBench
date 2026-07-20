# CI/CD Integration Tutorial

Add LogBench evaluation gates to your CI/CD pipeline.

## GitHub Actions

### Basic Evaluation Gate

```yaml
# .github/workflows/evaluation.yml
name: LLM Evaluation Gate

on:
  pull_request:
    branches: [main]

jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install LogBench
        run: pip install logbench

      - name: Run Evaluation
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          logbench ingest test_traces.jsonl
          logbench cluster
          logbench judge
          logbench generate

      - name: Quality Gate
        run: |
          python -c "
          from logbench.storage.sqlite import SQLiteStorage
          from logbench.config import load_config

          config = load_config()
          storage = SQLiteStorage(config.storage.sqlite_path)
          metrics = storage.get_metrics_summary()

          # Define your thresholds
          assert metrics['hallucination_rate'] < 0.05, \
              f'Hallucination rate {metrics[\"hallucination_rate\"]:.1%} exceeds 5%'
          assert metrics['avg_quality'] >= 7.0, \
              f'Avg quality {metrics[\"avg_quality\"]} below 7.0'

          print(f'PASS: quality={metrics[\"avg_quality\"]}, hallucination={metrics[\"hallucination_rate\"]:.1%}')
          "

      - name: Upload Report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: eval-report
          path: reports/
```

### Model Regression Gate

```yaml
      - name: Regression Test
        run: |
          logbench evaluate gpt-4o gpt-4o-mini
          python -c "
          from logbench.storage.sqlite import SQLiteStorage
          from logbench.config import load_config

          storage = SQLiteStorage(load_config().storage.sqlite_path)
          regressions = storage.list_regressions()

          if regressions:
              r = regressions[0]
              if r.deltas.get('accuracy', 0) < -0.05:
                  print(f'FAIL: Accuracy dropped {r.deltas[\"accuracy\"]:.1%}')
                  exit(1)
          print('PASS: No significant regression')
          "
```

## GitLab CI

```yaml
# .gitlab-ci.yml
evaluate:
  image: python:3.12
  script:
    - pip install logbench
    - logbench ingest test_traces.jsonl
    - logbench cluster
    - logbench judge
    - logbench generate
    - python -c "from logbench.storage.sqlite import SQLiteStorage; ..."
  artifacts:
    paths:
      - reports/
```

## Jenkins

```groovy
pipeline {
    agent { docker { image 'python:3.12' } }
    stages {
        stage('Evaluate') {
            steps {
                sh 'pip install logbench'
                sh 'logbench ingest test_traces.jsonl && logbench cluster && logbench judge && logbench generate'
            }
        }
        stage('Quality Gate') {
            steps {
                sh 'python -c "..."'
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'reports/**'
        }
    }
}
```

## Quality Thresholds

Configure in `logbench.yaml`:

```yaml
thresholds:
  hallucination_rate: 0.05     # Max 5%
  min_quality_score: 7.0       # Minimum avg quality
  max_latency_p95: 3000        # Max 3s p95 latency
  max_cost_per_eval: 0.10      # Max $0.10 per eval
```

## Using the SDK

```python
from logbench.sdk import LogBenchClient

with LogBenchClient(base_url="http://localhost:8000") as client:
    # Run pipeline
    client.ingest_file("test_traces.jsonl")
    client.run_clustering()
    client.run_judging()
    client.generate_dataset()

    # Check metrics
    metrics = client.get_metrics()
    assert metrics['hallucination_rate'] < 0.05
    assert metrics['avg_quality'] >= 7.0
```
