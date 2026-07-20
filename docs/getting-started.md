# Getting Started with LogBench

## 5-Minute Quick Start

### 1. Install

```bash
pip install logbench
```

### 2. Ingest Production Traces

```bash
logbench ingest sample_traces.jsonl
```

Your JSONL file should have one JSON object per line:
```json
{"trace_id":"t001","user_query":"How do I reset my password?","assistant_response":"Go to Settings > Security.","model":"gpt-4o-mini","latency":245}
```

### 3. Cluster Similar Interactions

```bash
logbench cluster
```

This groups similar queries using semantic embeddings and HDBSCAN clustering.

### 4. Auto-Label with LLM Judge

```bash
export OPENAI_API_KEY=sk-...
logbench judge
```

Each cluster gets labeled with intent, difficulty, quality score, and safety assessment.

### 5. Generate Evaluation Dataset

```bash
logbench generate
```

Produces a versioned JSONL dataset at `evals/2026-07-19/eval_dataset.jsonl`.

### 6. Run Regression Test

```bash
logbench evaluate gpt-4o gpt-4o-mini
```

Compares two models on your evaluation dataset.

### 7. Generate Report

```bash
logbench report
```

Outputs Markdown and HTML reports with charts to `reports/`.

### 8. Or Run Everything at Once

```bash
logbench weekly
```

Runs the full pipeline: cluster → judge → generate → report.

---

## What Just Happened

1. **Ingestion**: Your traces were normalized, deduplicated, and PII-anonymized
2. **Clustering**: Similar interactions were grouped (e.g., all password-reset queries)
3. **Edge Detection**: Small clusters, failure cases, and outliers were flagged
4. **Judging**: An LLM evaluated each cluster for quality, hallucination, and safety
5. **Dataset Generation**: A versioned JSONL eval dataset was produced
6. **Reporting**: Charts and metrics were generated

---

## Next Steps

- [Architecture Overview](./architecture.md)
- [Configuration Guide](./configuration.md)
- [RAG Evaluation Tutorial](./tutorials/rag-evaluation.md)
- [Agent Evaluation Tutorial](./tutorials/agent-evaluation.md)
- [CI/CD Integration](./tutorials/cicd-integration.md)
- [Plugin Development](./tutorials/plugin-development.md)
- [Deployment Guide](./deployment.md)
