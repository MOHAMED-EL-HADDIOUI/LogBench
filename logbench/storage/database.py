"""Abstract database interface with PostgreSQL and SQLite implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from logbench.models import (
    Cluster,
    EvalDataset,
    Judgment,
    RegressionResult,
    Trace,
    TraceStatus,
)


class Database(ABC):
    """Abstract database interface for metadata storage."""

    @abstractmethod
    async def initialize(self) -> None:
        """Create tables and indexes."""

    @abstractmethod
    async def close(self) -> None:
        """Close connections."""

    # ── Traces ────────────────────────────────────────────────────────

    @abstractmethod
    async def upsert_trace(self, trace: Trace, status: TraceStatus = TraceStatus.RAW) -> None: ...

    @abstractmethod
    async def get_trace(self, trace_id: str) -> Trace | None: ...

    @abstractmethod
    async def list_traces(
        self, status: TraceStatus | None = None, limit: int = 1000, offset: int = 0
    ) -> list[Trace]: ...

    @abstractmethod
    async def count_traces(self, status: TraceStatus | None = None) -> int: ...

    @abstractmethod
    async def get_content_hashes(self) -> set[str]: ...

    @abstractmethod
    async def update_trace_status(self, trace_id: str, status: TraceStatus) -> None: ...

    @abstractmethod
    async def bulk_upsert_traces(self, traces: list[Trace], status: TraceStatus = TraceStatus.RAW) -> int: ...

    # ── Clusters ──────────────────────────────────────────────────────

    @abstractmethod
    async def save_cluster(self, cluster: Cluster) -> int: ...

    @abstractmethod
    async def get_cluster(self, cluster_id: int) -> Cluster | None: ...

    @abstractmethod
    async def list_clusters(self) -> list[Cluster]: ...

    @abstractmethod
    async def delete_clusters(self) -> None: ...

    # ── Judgments ─────────────────────────────────────────────────────

    @abstractmethod
    async def save_judgment(self, judgment: Judgment) -> None: ...

    @abstractmethod
    async def get_judgment(self, cluster_id: int) -> Judgment | None: ...

    @abstractmethod
    async def list_judgments(self) -> list[Judgment]: ...

    # ── Eval Datasets ─────────────────────────────────────────────────

    @abstractmethod
    async def save_eval_dataset(self, dataset: EvalDataset) -> None: ...

    @abstractmethod
    async def get_eval_dataset(self, version: str) -> EvalDataset | None: ...

    @abstractmethod
    async def list_eval_datasets(self) -> list[dict[str, Any]]: ...

    # ── Regressions ───────────────────────────────────────────────────

    @abstractmethod
    async def save_regression(self, result: RegressionResult) -> None: ...

    @abstractmethod
    async def list_regressions(self) -> list[RegressionResult]: ...

    # ── Audit ─────────────────────────────────────────────────────────

    @abstractmethod
    async def log_audit(self, action: str, user: str, details: dict[str, Any] | None = None) -> None: ...

    @abstractmethod
    async def get_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]: ...

    # ── Metrics ───────────────────────────────────────────────────────

    @abstractmethod
    async def get_metrics_summary(self) -> dict[str, Any]: ...
