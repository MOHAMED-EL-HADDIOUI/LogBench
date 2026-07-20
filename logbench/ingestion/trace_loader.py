"""High-level trace loading orchestration — parse, deduplicate, anonymize, store."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from logbench.config import AppConfig
from logbench.ingestion.anonymizer import Anonymizer
from logbench.ingestion.parser import (
    parse_helicone_trace,
    parse_jsonl,
    parse_langfuse_trace,
    parse_langsmith_trace,
    parse_openai_trace,
    parse_phoenix_trace,
)
from logbench.models import Trace, TraceStatus
from logbench.storage.sqlite import SQLiteStorage

logger = logging.getLogger(__name__)

ADAPTERS = {
    "openai": parse_openai_trace,
    "langsmith": parse_langsmith_trace,
    "helicone": parse_helicone_trace,
    "langfuse": parse_langfuse_trace,
    "phoenix": parse_phoenix_trace,
}


class TraceLoader:
    """Load, clean, and store production traces."""

    def __init__(self, config: AppConfig, storage: SQLiteStorage) -> None:
        self.config = config
        self.storage = storage
        self.anonymizer = Anonymizer()

    def ingest(
        self,
        file_path: str | Path,
        adapter: str | None = None,
        anonymize: bool = True,
    ) -> int:
        """Ingest traces from a JSONL file. Returns count of new traces stored."""
        traces = list(parse_jsonl(file_path))
        logger.info("Parsed %d traces from %s", len(traces), file_path)

        existing_hashes = self.storage.get_content_hashes()
        new_count = 0

        for trace in traces:
            if not trace.trace_id:
                trace.trace_id = self._generate_id(trace)

            trace.content_hash = self._compute_hash(trace)

            if trace.content_hash in existing_hashes:
                continue

            if anonymize:
                trace = self.anonymizer.anonymize_trace(trace)

            self.storage.upsert_trace(trace, status=TraceStatus.CLEANED)
            existing_hashes.add(trace.content_hash)
            new_count += 1

        logger.info("Stored %d new traces (skipped %d duplicates)", new_count, len(traces) - new_count)
        return new_count

    def ingest_raw(self, data_list: list[dict], adapter: str | None = None) -> int:
        """Ingest traces from a list of raw dicts (for API endpoint)."""
        existing_hashes = self.storage.get_content_hashes()
        new_count = 0

        adapter_fn = ADAPTERS.get(adapter) if adapter else None

        for raw in data_list:
            if adapter_fn:
                trace = adapter_fn(raw)
            else:
                trace = self._raw_to_trace(raw)

            if not trace.trace_id:
                trace.trace_id = self._generate_id(trace)

            trace.content_hash = self._compute_hash(trace)

            if trace.content_hash in existing_hashes:
                continue

            trace = self.anonymizer.anonymize_trace(trace)
            self.storage.upsert_trace(trace, status=TraceStatus.CLEANED)
            existing_hashes.add(trace.content_hash)
            new_count += 1

        logger.info("Ingested %d new traces from raw data", new_count)
        return new_count

    def _raw_to_trace(self, data: dict) -> Trace:
        """Convert a raw dict to a Trace, trying common field names."""
        from logbench.ingestion.parser import _normalize_trace

        return _normalize_trace(data)

    def _compute_hash(self, trace: Trace) -> str:
        """Compute content hash for deduplication."""
        content = f"{trace.user_query}||{trace.assistant_response}"
        return hashlib.sha256(content.encode()).hexdigest()

    def _generate_id(self, trace: Trace) -> str:
        """Generate a deterministic trace ID from content."""
        content = f"{trace.user_query}||{trace.assistant_response}||{trace.timestamp}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
