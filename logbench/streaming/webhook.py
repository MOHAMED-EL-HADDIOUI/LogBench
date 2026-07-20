"""Webhook-based real-time trace ingestion."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from logbench.config import AppConfig
from logbench.ingestion.trace_loader import TraceLoader
from logbench.models import Trace
from logbench.storage.sqlite import SQLiteStorage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/events", tags=["streaming"])


class TraceEvent(BaseModel):
    event: str = "llm.completed"
    model: str = ""
    prompt: str = ""
    response: str = ""
    latency: float = 0
    tokens: int = 0
    feedback: str | None = None
    metadata: dict[str, Any] = {}


class BatchEvent(BaseModel):
    events: list[TraceEvent]


def get_router() -> APIRouter:
    """Get the streaming ingestion router."""
    return router


@router.post("/trace")
async def ingest_trace(event: TraceEvent) -> dict[str, Any]:
    """Ingest a single trace event via webhook."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)

    trace = Trace(
        trace_id=f"wh_{hash(event.prompt + event.response) % 10**12}",
        timestamp=datetime.now(UTC),
        user_query=event.prompt,
        assistant_response=event.response,
        latency=event.latency,
        model=event.model,
        tokens=event.tokens,
        feedback=event.feedback,
        metadata=event.metadata,
    )

    storage.upsert_trace(trace)
    logger.info("Webhook trace ingested: %s", trace.trace_id[:12])
    return {"status": "ok", "trace_id": trace.trace_id}


@router.post("/batch")
async def ingest_batch(event: BatchEvent) -> dict[str, Any]:
    """Ingest a batch of trace events."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)
    loader = TraceLoader(config, storage)

    raw = [
        {
            "trace_id": f"whb_{i}_{hash(e.prompt) % 10**8}",
            "timestamp": datetime.now(UTC).isoformat(),
            "user_query": e.prompt,
            "assistant_response": e.response,
            "latency": e.latency,
            "model": e.model,
            "tokens": e.tokens,
            "feedback": e.feedback,
            "metadata": e.metadata,
        }
        for i, e in enumerate(event.events)
    ]

    count = loader.ingest_raw(raw)
    logger.info("Webhook batch ingested: %d traces", count)
    return {"status": "ok", "ingested": count}
