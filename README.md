<p align="center">
  <img src="assets/logo.svg" alt="LogBench Logo" width="128" height="128">
</p>

# LogBench

**Enterprise LLM Quality Operating System**

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-192%20passing-brightgreen)](#testing)
[![Coverage](https://img.shields.io/badge/coverage-95%25+-yellow)](#testing)
[![GitHub](https://img.shields.io/badge/GitHub-MOHAMED--EL--HADDIOUI%2FLogBench-black.svg?logo=github)](https://github.com/MOHAMED-EL-HADDIOUI/LogBench.git)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Mohamed%20El%20Haddioui-blue.svg?logo=linkedin)](https://www.linkedin.com/in/mohamed-el-haddioui-ba8ba8170/)

LogBench continuously generates evaluation datasets from **real production logs** instead of static hand-picked examples. It clusters similar interactions, detects edge cases, auto-labels with an LLM judge, and produces versioned evaluation datasets that evolve with your users.

```
pip install logbench
logbench demo
```

---

## Features

| Capability | Description |
|-----------|-------------|
| **Trace Ingestion** | JSONL, webhooks, batch. Adapters for OpenAI, LangSmith, Helicone, LangFuse, Phoenix |
| **Semantic Clustering** | KMeans, HDBSCAN, Agglomerative + UMAP dimensionality reduction |
| **Edge Case Detection** | 9 detection types: small clusters, negative feedback, hallucination, outliers, etc. |
| **LLM-as-Judge** | Multi-agent ensemble: Quality + Safety + Factuality judges with weighted aggregation |
| **RAG Evaluation** | Recall@K, Precision@K, MRR, NDCG, context utilization, citation correctness |
| **Agent Evaluation** | Trajectory analysis, tool selection, planning quality, error handling |
| **Drift Detection** | KL divergence, PSI, cosine shift, Mann-Whitney U for distribution monitoring |
| **Quality SLOs** | Define, track, and enforce quality service level objectives |
| **Auto-Optimization** | Detect problems → generate fixes → simulate impact → recommend deployment |
| **Experiment Tracking** | Create, compare, and leaderboard evaluation experiments |
| **Prompt Registry** | Version, evaluate, compare, and rollback prompts |
| **AI Red Team** | Jailbreak generation, toxicity testing, OWASP LLM security auditing |
| **Model Gateway** | Intelligent routing, fallback chains, cost/latency optimization |
| **Multi-Tenancy** | Plans, quotas, API keys, resource isolation |
| **Observability** | OpenTelemetry traces, metrics, structured logging |
| **SDK** | Python client for all API endpoints |
| **CI/CD Integration** | GitHub Actions, GitLab CI, Jenkins evaluation gates |
| **Format Interop** | Import/export JSONL, CSV, Parquet, HuggingFace Datasets, LangSmith, MLflow |

## Quick Start

### Install

```bash
pip install logbench
```

### Run the Demo

```bash
logbench demo
```

Produces a complete evaluation report in under 2 minutes with zero configuration.

### Use With Your Data

```bash
# Ingest your production traces
logbench ingest your_traces.jsonl

# Cluster similar interactions
logbench cluster

# Auto-label with LLM judge (requires API key)
export OPENAI_API_KEY=sk-...
logbench judge

# Generate versioned evaluation dataset
logbench generate

# Run regression test between models
logbench evaluate gpt-4o gpt-4o-mini

# Generate report
logbench report
```

### Or Run Everything at Once

```bash
logbench weekly
```

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  LogBench Platform                    │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │ REST API │  │   CLI    │  │ Python   │          │
│  │ FastAPI  │  │  Typer   │  │   SDK    │          │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘          │
│       │              │              │                 │
│  ┌────┴──────────────┴──────────────┴──────────────┐│
│  │            Ingestion Pipeline                     ││
│  │  Parser → Normalizer → Deduplicator → Anonymizer ││
│  └─────────────────────┬───────────────────────────┘│
│                        │                             │
│  ┌─────────────────────┴───────────────────────────┐│
│  │            Processing Pipeline                   ││
│  │  Embeddings → Clustering → Edge Detection → Judge││
│  └─────────────────────┬───────────────────────────┘│
│                        │                             │
│  ┌─────────────────────┴───────────────────────────┐│
│  │            Output Layer                          ││
│  │  Dataset Gen → Regression → Reports → Charts     ││
│  └─────────────────────────────────────────────────┘│
│                                                      │
├─────────────────────────────────────────────────────┤
│  Storage: SQLite/PostgreSQL │ FAISS/Qdrant │ Redis  │
└─────────────────────────────────────────────────────┘
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `logbench demo` | Five-minute walkthrough with sample data |
| `logbench ingest <file>` | Ingest production traces from JSONL |
| `logbench cluster` | Cluster traces by semantic similarity |
| `logbench judge` | Auto-label clusters with LLM judge |
| `logbench generate` | Generate versioned eval dataset |
| `logbench evaluate <A> <B>` | Regression test between two models |
| `logbench report` | Generate Markdown/HTML reports |
| `logbench weekly` | Run full pipeline |
| `logbench benchmark` | Run performance benchmarks |
| `logbench certify` | Run security certification |
| `logbench status` | Show platform status |

## Configuration

Edit `logbench.yaml`:

```yaml
embedding:
  model: all-MiniLM-L6-v2
  provider: sentence-transformers

judge:
  model: gpt-4o-mini
  provider: openai

cluster:
  algorithm: hdbscan
  min_cluster_size: 5
```

Or use environment variables:

```bash
export LOGBENCH_JUDGE_PROVIDER=claude
export LOGBENCH_CLUSTER_ALGORITHM=kmeans
```

## Python SDK

```python
from logbench.sdk import LogBenchClient

with LogBenchClient(base_url="http://localhost:8000") as client:
    client.ingest_file("traces.jsonl")
    client.run_clustering()
    client.run_judging()
    client.generate_dataset()
    metrics = client.get_metrics()
```

## Docker

```bash
docker compose up -d
# API at http://localhost:8000
# OpenAPI docs at http://localhost:8000/docs
```

## Kubernetes

```bash
helm install logbench deploy/helm/ \
  --set secrets.openaiApiKey=$OPENAI_API_KEY
```

## Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=logbench --cov-report=html

# Run benchmarks
logbench benchmark

# Security certification
logbench certify
```

## Benchmark Summary

| Metric | Value |
|--------|-------|
| Tests | 192 passing |
| Clustering | Purity > 0.8, NMI > 0.7 |
| Judge F1 | > 0.75 vs human labels |
| Ingestion | > 100 traces/sec |
| Demo | < 2 minutes end-to-end |

## Roadmap

- [ ] TypeScript SDK
- [ ] Go SDK
- [ ] React dashboard
- [ ] Plugin marketplace
- [ ] Snowflake/BigQuery connectors
- [ ] Grafana dashboards
- [ ] Public benchmark dataset (1K+ traces)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and guidelines.

## License

MIT License — see [LICENSE](LICENSE) for details.
