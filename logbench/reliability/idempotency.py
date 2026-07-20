"""Idempotency guard — prevent duplicate operations."""

from __future__ import annotations

import hashlib
import time
from typing import Any


class IdempotencyGuard:
    """Ensure operations are executed only once within a time window."""

    def __init__(self, ttl_seconds: float = 3600) -> None:
        self.ttl = ttl_seconds
        self._seen: dict[str, float] = {}

    def _make_key(self, operation: str, params: dict[str, Any] | None = None) -> str:
        content = operation + str(sorted((params or {}).items()))
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def check(self, operation: str, params: dict[str, Any] | None = None) -> bool:
        """Check if operation was already executed. Returns True if new."""
        key = self._make_key(operation, params)
        now = time.time()

        # Clean expired entries
        self._seen = {k: v for k, v in self._seen.items() if now - v < self.ttl}

        if key in self._seen:
            return False
        self._seen[key] = now
        return True

    def mark(self, operation: str, params: dict[str, Any] | None = None) -> None:
        """Mark an operation as executed."""
        key = self._make_key(operation, params)
        self._seen[key] = time.time()

    def is_duplicate(self, operation: str, params: dict[str, Any] | None = None) -> bool:
        """Check if operation is a duplicate (convenience method)."""
        return not self.check(operation, params)

    def get_stats(self) -> dict[str, Any]:
        return {"tracked_operations": len(self._seen), "ttl_seconds": self.ttl}
