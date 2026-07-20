# LogBench Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────┐
│                    LogBench Platform                      │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │ REST API │  │ Webhook  │  │   CLI    │  │ Worker │ │
│  │ (FastAPI)│  │ Endpoint │  │ (Typer)  │  │ Queue  │ │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └───┬────┘ │
│       │              │              │              │      │
│  ┌────┴──────────────┴──────────────┴──────────────┴───┐ │
│  │              Ingestion Pipeline                      │ │
│  │  Parser → Normalizer → Deduplicator → Anonymizer    │ │
│  └────────────────────┬────────────────────────────────┘ │
│                       │                                  │
│  ┌────────────────────┴────────────────────────────────┐ │
│  │              Processing Pipeline                     │ │
│  │  Embeddings → Clustering → Edge Detection → Judge   │ │
│  └────────────────────┬────────────────────────────────┘ │
│                       │                                  │
│  ┌────────────────────┴────────────────────────────────┐ │
│  │              Output Layer                            │ │
│  │  Dataset Gen → Regression → Reports → Charts        │ │
│  └─────────────────────────────────────────────────────┘ │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  Storage: PostgreSQL │ FAISS/Qdrant │ Redis │ S3        │
└─────────────────────────────────────────────────────────┘
```

## Data Flow

1. **Ingest**: Production traces enter via API, webhook, or CLI
2. **Clean**: PII anonymized, duplicates removed, format normalized
3. **Embed**: Text converted to vectors (SentenceTransformers/OpenAI/BGE)
4. **Cluster**: Similar interactions grouped (HDBSCAN/KMeans/Agglomerative)
5. **Detect**: Edge cases flagged (small clusters, failures, outliers)
6. **Judge**: LLM-as-Judge evaluates each cluster (quality/safety/factuality)
7. **Generate**: Versioned JSONL eval datasets produced
8. **Regress**: New models tested against eval datasets
9. **Report**: Markdown/HTML reports with charts generated

## Components

### API Layer
- FastAPI with async support
- JWT authentication + RBAC
- Rate limiting middleware
- OpenAPI documentation

### Worker Layer
- Async task queue with retries
- Exponential backoff
- Dead letter queue
- Background processing

### Storage Layer
- PostgreSQL (metadata, async)
- SQLite (local fallback)
- FAISS/Qdrant/Chroma (vectors)
- Redis (caching, queues)

### Judge Layer
- Multi-agent ensemble
- Quality, Safety, Factuality judges
- Weighted aggregation
- Confidence scoring
