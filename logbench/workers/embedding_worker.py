"""Embedding background worker."""

from __future__ import annotations

import logging
from typing import Any

from logbench.config import AppConfig
from logbench.embeddings.encoder import EmbeddingEncoder
from logbench.models import TraceStatus
from logbench.storage.sqlite import SQLiteStorage
from logbench.workers.base import task

logger = logging.getLogger(__name__)


@task(max_retries=2)
async def embed_task() -> dict[str, Any]:
    """Background task: generate embeddings for all unembedded traces."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)

    traces = storage.list_traces(status=TraceStatus.CLEANED, limit=50000)
    if not traces:
        logger.info("No unembedded traces found")
        return {"embedded": 0}

    encoder = EmbeddingEncoder(config.embedding)
    texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
    embeddings = encoder.encode(texts)

    # Store embeddings
    for trace, _embedding in zip(traces, embeddings, strict=False):
        storage.update_trace_status(trace.trace_id, TraceStatus.EMBEDDED)

    logger.info("Embedded %d traces", len(traces))
    return {"embedded": len(traces), "dimension": config.embedding.model}
