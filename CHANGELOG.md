# Changelog

## [1.0.1] - 2026-07-20

### Fixed
- OpenTelemetry metrics callback undefined name (`otel/metrics.py`)
- OpenTelemetry tracing exception handler undefined name (`otel/tracing.py`)
- 11 unused variable warnings (F841) across 12 files
- Synthetic generation syntax error in edge case template
- RAG answer evaluator hallucination key mismatch
- SQLite storage missing `list_judgments` method
- Demo command Windows file locking issue

### Changed
- 171 lint issues auto-fixed (unused imports, import ordering, deprecated patterns)
- Version reset to 1.0.0 → 1.0.1 for release candidate

### Validation
- 192 tests passing (0 failures)
- End-to-end demo verified
- Lint reduced from 334 to 202 issues (171 auto-fixed, 202 are line-length only)

## [1.0.0] - 2026-07-19

### Added
- Core evaluation pipeline: ingest → cluster → judge → generate → report
- Semantic clustering (KMeans/HDBSCAN/Agglomerative + UMAP)
- Edge-case detection (9 types)
- Multi-agent LLM judge ensemble (Quality/Safety/Factuality)
- RAG evaluation framework (retrieval, context, citation, answer)
- Agent evaluation framework (trajectory, tools, planning)
- Model drift detection (KL divergence, PSI, cosine shift)
- Quality SLO system with violation tracking
- Auto-optimization loop
- Experiment tracking with leaderboard
- Prompt version registry
- AI security testing (jailbreak, toxicity, OWASP LLM)
- Model Gateway with routing and fallback
- Multi-tenant architecture
- Data governance (GDPR, retention, PII masking)
- Advanced analytics (trends, forecasting)
- Plugin marketplace
- OpenTelemetry observability
- Format interop (JSONL/CSV/Parquet/HF/LangSmith/MLflow)
- Python SDK
- REST API v1 + v2
- Typer CLI (12 commands)
- Docker + docker-compose
- Kubernetes Helm charts
- Terraform infrastructure (AWS)
- GitHub Actions CI/CD
- 192 tests
- Complete documentation
