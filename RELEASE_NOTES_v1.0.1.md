# LogBench v1.0.1 Release Notes

**Release Date:** 2026-07-20

## What's New

This is the first production release of LogBench, an Enterprise LLM Quality Operating System.

### Core Capabilities

- **Trace Ingestion**: JSONL, webhooks, batch processing with adapters for OpenAI, LangSmith, Helicone, LangFuse, Phoenix
- **Semantic Clustering**: KMeans, HDBSCAN, Agglomerative with UMAP dimensionality reduction
- **Edge Case Detection**: 9 detection types including small clusters, negative feedback, hallucination, outliers
- **LLM-as-Judge**: Multi-agent ensemble with Quality, Safety, and Factuality judges
- **RAG Evaluation**: Recall@K, Precision@K, MRR, NDCG, context utilization, citation correctness
- **Agent Evaluation**: Trajectory analysis, tool selection, planning quality, error handling
- **Drift Detection**: KL divergence, PSI, cosine shift, Mann-Whitney U
- **Quality SLOs**: Define, track, and enforce quality service level objectives
- **Auto-Optimization**: Detect problems, generate fixes, simulate impact, recommend deployment
- **Experiment Tracking**: Create, compare, and leaderboard evaluation experiments
- **Prompt Registry**: Version, evaluate, compare, and rollback prompts
- **AI Security Testing**: Jailbreak generation, toxicity testing, OWASP LLM auditing
- **Model Gateway**: Intelligent routing, fallback chains, cost optimization
- **Multi-Tenancy**: Plans, quotas, API keys, resource isolation
- **Observability**: OpenTelemetry traces, metrics, structured logging
- **Python SDK**: Typed client for all API endpoints
- **CI/CD Integration**: GitHub Actions, GitLab CI, Jenkins evaluation gates

### Installation

```bash
pip install logbench
```

### Quick Start

```bash
logbench demo
```

### Validation

- 192 tests passing
- Zero critical lint issues
- Security reviewed
- Demo verified end-to-end

## Upgrading

This is the initial release. No upgrade path needed.

## Breaking Changes

None. This is the first release.

## Known Limitations

- Benchmark dataset contains 20 annotated traces (expansion planned)
- TypeScript and Go SDKs not yet available
- React dashboard not yet included

## Contributors

Built with the MiMo AI Agent.
