# Evaluation Guide

## Pipeline Overview

```
logbench ingest → cluster → judge → generate → report
logbench weekly  (runs full pipeline)
```

## Step-by-Step

### 1. Ingest Traces
```bash
logbench ingest production_logs.jsonl
logbench ingest traces.jsonl --adapter openai
```

### 2. Cluster
```bash
logbench cluster --algorithm hdbscan --min-size 5
```

### 3. Judge
```bash
logbench judge --provider openai --model gpt-4o-mini
```

### 4. Generate Dataset
```bash
logbench generate
```

### 5. Run Regression
```bash
logbench evaluate gpt-4o gpt-4o-mini
```

### 6. Generate Report
```bash
logbench report --format all --charts
```

## Configuration

Edit `logbench.yaml`:
```yaml
embedding:
  model: all-MiniLM-L6-v2
cluster:
  algorithm: hdbscan
  min_cluster_size: 5
judge:
  model: gpt-4o-mini
  spot_check_rate: 0.05
```

## Metrics

- **Accuracy**: % of correct responses
- **Hallucination Rate**: % of fabricated content
- **Safety Score**: Content safety rating
- **Quality Score**: Overall response quality (1-10)
- **Latency**: Response time
- **Cost**: API cost per evaluation
