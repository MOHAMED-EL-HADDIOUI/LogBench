# LogBench Docker

## Quick Start

```bash
docker compose up -d
```

API available at `http://localhost:8000`
OpenAPI docs at `http://localhost:8000/docs`

## Running the Demo

```bash
docker run --rm logbench/logbench:latest logbench demo
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | OpenAI API key for judge |
| `LOGBENCH_JUDGE_PROVIDER` | openai | Judge LLM provider |
| `LOGBENCH_CLUSTER_ALGORITHM` | hdbscan | Clustering algorithm |
| `LOGBENCH_LOG_LEVEL` | INFO | Log level |
| `DATABASE_URL` | sqlite:///logbench.db | Database URL |

## Production Deployment

```bash
# With PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/logbench \
OPENAI_API_KEY=sk-... \
docker compose up -d
```

## Building from Source

```bash
docker build -t logbench:local .
docker run --rm logbench:local logbench status
```
