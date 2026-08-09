# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LogBench continuously generates evaluation datasets from **real production logs** rather than static hand-picked examples. It ingests traces, clusters similar interactions, detects edge cases, labels them with an LLM judge, and emits versioned evaluation datasets that evolve with real user traffic.

## Core Architecture

The package (`logbench/`) is a set of flat pipeline modules rather than a layered framework. The primary user entry point is `logbench/cli.py` (Typer). Individual commands form a dependency chain:

```
ingest → cluster → judge → generate → evaluate → report
```

Each stage reads its input from the database and writes artifacts back to it (or to disk), so state flows through `SQLiteStorage` (`logbench/storage/sqlite.py`), not through module-to-module calls:

1. **`cli ingest`** — `ingestion/trace_loader.py` parses JSONL (via `ingestion/parser.py`, with adapters for OpenAI/LangSmith/Helicone/LangFuse/Phoenix), anonymizes PII, and dedups by `content_hash` (sha256 of `user_query || assistant_response`). New traces stored with status `CLEANED`; raw dicts normalized via `_normalize_trace`.
2. **`cli cluster`** — encodes `user_query + assistant_response[:200]` via `embeddings/encoder.py` (SentenceTransformers/OpenAI/BGE), then `clustering/cluster.py` groups them (HDBSCAN default, also KMeans/Agglomerative, optional UMAP dim-reduction), then `clustering/edge_cases.py` flags 9 edge-case types.
3. **`cli judge`** — `judge/llm_judge.py` calls an external LLM (OpenAI/Claude/Gemini/DeepSeek/local) with a parsed JSON prompt to produce a `Judgment` per cluster (quality, difficulty, hallucination, failure mode). **Requires an API key** (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, etc.) — no offline fallback.
4. **`cli generate`** — `datasets/generator.py` needs clusters + judgments; produces a versioned `EvalDataset` (version = `%Y-%m-%d` per `datasets/versioning.py`), diffed against previous (new/removed clusters).
5. **`cli evaluate`** — `regression/evaluator.py` runs two model names against latest generated dataset, compares metrics into `RegressionResult`.
6. **`cli report`** — renders Markdown/HTML from stored clusters + judgments via `logbench/reports/`.

`cli weekly` duplicates steps 2–5 inline (cluster → judge → generate → report) rather than calling subcommands, so changes to a stage's logic must land in both places.

### Key Models (`logbench/models.py`)

`Trace` (with `TraceStatus` lifecycle: RAW → CLEANED → EMBEDDED → CLUSTERED → JUDGED), `Cluster` (with `EdgeCaseType`), `Judgment` (with `Difficulty`), `EvalItem` / `EvalDataset` (versioned JSONL under `evals/`), `ModelResult` / `RegressionResult`, `Report`. These Pydantic v2 models are shared across all layers; changing a field requires updating both `storage/sqlite.py` (SQLAlchemy row mappings) and any module that constructs it.

## Configuration

Loaded in `logbench/config.py`: Pydantic `AppConfig` (nested `EmbeddingConfig`, `JudgeConfig`, `ClusterConfig`, `DatasetConfig`, `RegressionConfig`, `ReportConfig`, `StorageConfig`) is hydrated from `logbench.yaml`, with every field overridable via `LOGBENCH_*` env vars (e.g. `LOGBENCH_JUDGE_PROVIDER=claude`). Config is instantiated per-command via `load_config()`.

## Commands

```bash
pip install -e ".[dev]"

# Run everything / individual steps
logbench demo           # self-contained sample-data walkthrough, no API keys needed
logbench ingest <file>  # → cluster → judge → generate → evaluate → report
logbench weekly         # run the full pipeline inline

# Tests / style
pytest tests/ -v                        # all tests
pytest tests/ -k test_name              # single test by name
pytest tests/integration/ -v            # FastAPI + storage integration
pytest --cov=logbench --cov-report=html # coverage
ruff check . && ruff format . --check   # linting
mypy logbench/                          # type checking (strict mode)
```

## Project Structure Notes

- `tests/` mirrors `logbench/` 1:1 — each top-level module has a matching `tests/test_<module>.py` (unit tests, fixtures in `tests/conftest.py` supply `storage`, `config`, `sample_*` objects). `tests/integration/` covers API, database, and vector-store integration. `tests/e2e/`, `tests/load/`, `tests/security/`, `tests/enterprise/` are empty scaffolding.
- `logbench/agents/` (analyzer, evaluation_agent, optimizer, recommendation), `logbench/sdk/client.py`, `logbench/otel/`, `logbench/security/`, `logbench/tenants/`, `logbench/gateway/`, `logbench/rag_eval/`, `logbench/agent_eval/`, `logbench/slo/`, `logbench/drift/`, `logbench/marketplace/` are optional capability modules surfaced through `logbench/` imports — they do not appear in the core 9-step pipeline above.
- `benchmarks/run_benchmarks.py` and `logbench/benchmarks/suite.py` are perf harnesses; `scripts/certify.sh` wraps the security certification command.
- Docs: `docs/architecture.md` (diagram, data flow), `docs/configuration.md`, `docs/evaluation-guide.md` (RAG/agent evaluation), `docs/tutorials/`.

## Conventions & Gotchas

- Every module uses `from __future__ import annotations`; classes are public with `@`-decorated method exposure. Type hints are strict (`mypy --strict` via `pyproject.toml`).
- Adding a `provider` to `llm_judge` means adding a `_call_<provider>` method; the judge parses LLM output as JSON to build the `Judgment`.
- Storage is SQLite by default (FAISS default vector store); `StorageConfig.vector_store` can switch to Chroma/Qdrant (optional extras `[chroma]`, `[qdrant]`, `[postgres]`).
- All timestamps use `datetime.UTC` via `datetime.now(UTC)` in `_normalize_trace` — be consistent with timezone handling when comparing them.
- The pipeline writes real artifacts to disk (`evals/`, `reports/`, `logbench.db`, `vector_store/`) relative to the **current working directory** when run via CLI — this is not sandboxed or cleaned up.
- API keys are read from env (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`); the docker-compose passes them through. Never commit or log them.