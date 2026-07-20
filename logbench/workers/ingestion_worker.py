"""Ingestion background worker."""

from __future__ import annotations

import logging

from logbench.config import AppConfig
from logbench.ingestion.trace_loader import TraceLoader
from logbench.storage.sqlite import SQLiteStorage
from logbench.workers.base import task

logger = logging.getLogger(__name__)


@task(max_retries=3)
async def ingest_task(file_path: str, adapter: str | None = None, anonymize: bool = True) -> int:
    """Background task: ingest traces from a JSONL file."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)
    loader = TraceLoader(config, storage)
    count = loader.ingest(file_path, adapter=adapter, anonymize=anonymize)
    logger.info("Ingestion task completed: %d traces from %s", count, file_path)
    return count


@task(max_retries=3)
async def ingest_batch_task(data_list: list[dict], adapter: str | None = None) -> int:
    """Background task: ingest traces from raw dicts."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)
    loader = TraceLoader(config, storage)
    count = loader.ingest_raw(data_list, adapter=adapter)
    logger.info("Batch ingestion task completed: %d traces", count)
    return count
