# Configuration

LogBench is configured via `logbench.yaml` or environment variables.

## Configuration File

```yaml
# logbench.yaml

embedding:
  model: all-MiniLM-L6-v2        # SentenceTransformer model
  provider: sentence-transformers  # sentence-transformers | openai | bge
  cache_enabled: true
  batch_size: 256

judge:
  model: gpt-4o-mini
  provider: openai                 # openai | claude | gemini | deepseek | local
  temperature: 0.0
  spot_check_rate: 0.05            # 5% of traces for human review

cluster:
  algorithm: hdbscan               # kmeans | hdbscan | agglomerative
  min_cluster_size: 5
  use_umap: true
  umap_n_neighbors: 15
  umap_n_components: 5

dataset:
  output_dir: evals
  min_samples_per_cluster: 2
  max_samples_per_cluster: 50

storage:
  sqlite_path: logbench.db
  vector_store: faiss              # faiss | qdrant | chroma

report:
  output_dir: reports
  include_charts: true

log_level: INFO
```

## Environment Variables

Override any config with `LOGBENCH_` prefix:

```bash
export LOGBENCH_EMBEDDING_MODEL=text-embedding-3-small
export LOGBENCH_JUDGE_PROVIDER=claude
export LOGBENCH_CLUSTER_ALGORITHM=kmeans
export LOGBENCH_STORAGE_SQLITE_PATH=/data/logbench.db
```

## Database

### SQLite (Default)
```yaml
storage:
  sqlite_path: logbench.db
```

### PostgreSQL
```bash
export DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/logbench
```

## Vector Store

### FAISS (Default, Local)
```yaml
storage:
  vector_store: faiss
```

### Qdrant (Distributed)
```bash
pip install logbench[qdrant]
```
```yaml
storage:
  vector_store: qdrant
  qdrant_url: http://localhost:6333
```

### Chroma
```bash
pip install logbench[chroma]
```
```yaml
storage:
  vector_store: chroma
```

## LLM Provider Keys

```bash
export OPENAI_API_KEY=sk-...
export ANTHROPIC_API_KEY=sk-ant-...
export GEMINI_API_KEY=...
export DEEPSEEK_API_KEY=...
```
