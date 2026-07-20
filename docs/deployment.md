# Deployment Guide

## Docker Compose (Development)

```bash
docker compose up -d
```

## Kubernetes (Production)

```bash
# Install with Helm
helm install logbench deploy/helm/ \
  --set env.LOGBENCH_JUDGE_PROVIDER=openai \
  --set secrets.openaiApiKey=$OPENAI_API_KEY

# Check status
kubectl get pods -l app=logbench
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | sqlite:///logbench.db | Database connection string |
| `LOGBENCH_JWT_SECRET` | change-me | JWT signing secret |
| `OPENAI_API_KEY` | - | OpenAI API key for judge |
| `LOGBENCH_JUDGE_PROVIDER` | openai | Judge LLM provider |
| `LOGBENCH_CLUSTER_ALGORITHM` | hdbscan | Clustering algorithm |
| `LOGBENCH_LOG_LEVEL` | INFO | Log level |

## Health Checks

```bash
curl http://localhost:8000/health
```

## Scaling

- API: Horizontal Pod Autoscaler (2-10 replicas)
- Workers: Scale independently based on queue depth
- Database: PostgreSQL with connection pooling
- Vectors: Qdrant cluster mode for millions of traces
