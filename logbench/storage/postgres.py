"""PostgreSQL implementation of the Database interface using async SQLAlchemy."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from logbench.models import (
    Cluster,
    EvalDataset,
    EvalItem,
    Judgment,
    ModelResult,
    RegressionResult,
    Trace,
    TraceStatus,
)
from logbench.storage.database import Database

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class TraceRow(Base):  # type: ignore[valid-type]
    __tablename__ = "traces"

    trace_id = Column(String, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    user_query = Column(Text, nullable=False)
    assistant_response = Column(Text, nullable=False)
    latency = Column(Float, default=0.0)
    model = Column(String, default="", index=True)
    tokens = Column(Integer, default=0)
    feedback = Column(String, nullable=True)
    metadata_json = Column(Text, default="{}")
    content_hash = Column(String, index=True)
    status = Column(String, default=TraceStatus.RAW.value, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))


class ClusterRow(Base):  # type: ignore[valid-type]
    __tablename__ = "clusters"

    cluster_id = Column(Integer, primary_key=True, autoincrement=True)
    label = Column(String, default="")
    trace_ids_json = Column(Text, default="[]")
    centroid_json = Column(Text, default="[]")
    size = Column(Integer, default=0)
    is_edge_case = Column(Integer, default=0)
    edge_case_types_json = Column(Text, default="[]")
    edge_case_confidence = Column(Float, default=0.0)
    representative_samples_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))

    __table_args__ = (Index("ix_clusters_edge_case", "is_edge_case"),)


class JudgmentRow(Base):  # type: ignore[valid-type]
    __tablename__ = "judgments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cluster_id = Column(Integer, nullable=False, index=True)
    label = Column(String, default="")
    difficulty = Column(String, default="medium")
    quality = Column(Integer, default=5)
    hallucination = Column(Integer, default=0)
    tool_failure = Column(Integer, default=0)
    safety_concern = Column(Integer, default=0)
    edge_case = Column(Integer, default=0)
    reasoning_quality = Column(Integer, default=5)
    groundedness = Column(Integer, default=5)
    reason = Column(Text, default="")
    primary_intent = Column(String, default="")
    failure_mode = Column(String, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))


class EvalDatasetRow(Base):  # type: ignore[valid-type]
    __tablename__ = "eval_datasets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String, nullable=False, unique=True, index=True)
    total_clusters = Column(Integer, default=0)
    new_clusters = Column(Integer, default=0)
    removed_clusters = Column(Integer, default=0)
    coverage = Column(Float, default=0.0)
    items_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))


class RegressionRow(Base):  # type: ignore[valid-type]
    __tablename__ = "regressions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_a_name = Column(String, default="")
    model_b_name = Column(String, default="")
    deltas_json = Column(Text, default="{}")
    summary = Column(Text, default="")
    model_a_json = Column(Text, default="{}")
    model_b_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))


class AuditLogRow(Base):  # type: ignore[valid-type]
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    action = Column(String, nullable=False, index=True)
    user_name = Column(String, default="system")
    details_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))


class HumanReviewRow(Base):  # type: ignore[valid-type]
    __tablename__ = "human_reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cluster_id = Column(Integer, nullable=False, index=True)
    reviewer = Column(String, default="")
    status = Column(String, default="pending", index=True)
    label_override = Column(String, nullable=True)
    expected_override = Column(Text, nullable=True)
    comments = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime, default=lambda: datetime.now(UTC))


class PostgresDatabase(Database):
    """Async PostgreSQL database using SQLAlchemy 2.x."""

    def __init__(self, url: str | None = None) -> None:
        self.url = url or "postgresql+asyncpg://logbench:logbench@localhost:5432/logbench"
        self.engine: AsyncEngine | None = None
        self._session_factory: sessionmaker | None = None

    async def initialize(self) -> None:
        self.engine = create_async_engine(self.url, pool_size=20, max_overflow=10, pool_pre_ping=True)
        self._session_factory = sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("PostgreSQL database initialized: %s", self.url.split("@")[-1])

    async def close(self) -> None:
        if self.engine:
            await self.engine.dispose()

    def _session(self) -> AsyncSession:
        assert self._session_factory is not None, "Call initialize() first"
        return self._session_factory()

    # ── Traces ────────────────────────────────────────────────────────

    async def upsert_trace(self, trace: Trace, status: TraceStatus = TraceStatus.RAW) -> None:
        async with self._session() as s:
            existing = await s.get(TraceRow, trace.trace_id)
            data = {
                "trace_id": trace.trace_id,
                "timestamp": trace.timestamp,
                "user_query": trace.user_query,
                "assistant_response": trace.assistant_response,
                "latency": trace.latency,
                "model": trace.model,
                "tokens": trace.tokens,
                "feedback": trace.feedback,
                "metadata_json": json.dumps(trace.metadata),
                "content_hash": trace.content_hash,
                "status": status.value,
            }
            if existing:
                for k, v in data.items():
                    setattr(existing, k, v)
            else:
                s.add(TraceRow(**data))
            await s.commit()

    async def get_trace(self, trace_id: str) -> Trace | None:
        async with self._session() as s:
            row = await s.get(TraceRow, trace_id)
            if not row:
                return None
            return self._row_to_trace(row)

    async def list_traces(
        self, status: TraceStatus | None = None, limit: int = 1000, offset: int = 0
    ) -> list[Trace]:
        async with self._session() as s:
            q = text("SELECT * FROM traces")
            params: dict[str, Any] = {"limit": limit, "offset": offset}
            if status:
                q = text("SELECT * FROM traces WHERE status = :status LIMIT :limit OFFSET :offset")
                params["status"] = status.value
            else:
                q = text("SELECT * FROM traces LIMIT :limit OFFSET :offset")
            result = await s.execute(q, params)
            rows = result.fetchall()
            return [self._row_to_trace(r) for r in rows]

    async def count_traces(self, status: TraceStatus | None = None) -> int:
        async with self._session() as s:
            if status:
                result = await s.execute(
                    text("SELECT COUNT(*) FROM traces WHERE status = :status"), {"status": status.value}
                )
            else:
                result = await s.execute(text("SELECT COUNT(*) FROM traces"))
            return int(result.scalar() or 0)

    async def get_content_hashes(self) -> set[str]:
        async with self._session() as s:
            result = await s.execute(text("SELECT content_hash FROM traces"))
            return {r.content_hash for r in result.fetchall() if r.content_hash}

    async def update_trace_status(self, trace_id: str, status: TraceStatus) -> None:
        async with self._session() as s:
            await s.execute(
                text("UPDATE traces SET status = :status WHERE trace_id = :tid"),
                {"status": status.value, "tid": trace_id},
            )
            await s.commit()

    async def bulk_upsert_traces(self, traces: list[Trace], status: TraceStatus = TraceStatus.RAW) -> int:
        count = 0
        async with self._session() as s:
            for trace in traces:
                existing = await s.get(TraceRow, trace.trace_id)
                data = {
                    "trace_id": trace.trace_id,
                    "timestamp": trace.timestamp,
                    "user_query": trace.user_query,
                    "assistant_response": trace.assistant_response,
                    "latency": trace.latency,
                    "model": trace.model,
                    "tokens": trace.tokens,
                    "feedback": trace.feedback,
                    "metadata_json": json.dumps(trace.metadata),
                    "content_hash": trace.content_hash,
                    "status": status.value,
                }
                if existing:
                    for k, v in data.items():
                        setattr(existing, k, v)
                else:
                    s.add(TraceRow(**data))
                count += 1
            await s.commit()
        return count

    # ── Clusters ──────────────────────────────────────────────────────

    async def save_cluster(self, cluster: Cluster) -> int:
        async with self._session() as s:
            row = ClusterRow(
                label=cluster.label,
                trace_ids_json=json.dumps(cluster.trace_ids),
                centroid_json=json.dumps(cluster.centroid),
                size=cluster.size,
                is_edge_case=int(cluster.is_edge_case),
                edge_case_types_json=json.dumps(
                    [t.value if hasattr(t, "value") else str(t) for t in cluster.edge_case_types]
                ),
                edge_case_confidence=cluster.edge_case_confidence,
                representative_samples_json=json.dumps(cluster.representative_samples),
            )
            s.add(row)
            await s.commit()
            await s.refresh(row)
            return row.cluster_id  # type: ignore[return-value]

    async def get_cluster(self, cluster_id: int) -> Cluster | None:
        async with self._session() as s:
            row = await s.get(ClusterRow, cluster_id)
            if not row:
                return None
            return self._row_to_cluster(row)

    async def list_clusters(self) -> list[Cluster]:
        async with self._session() as s:
            result = await s.execute(text("SELECT * FROM clusters"))
            return [self._row_to_cluster(r) for r in result.fetchall()]

    async def delete_clusters(self) -> None:
        async with self._session() as s:
            await s.execute(text("DELETE FROM clusters"))
            await s.commit()

    # ── Judgments ─────────────────────────────────────────────────────

    async def save_judgment(self, judgment: Judgment) -> None:
        async with self._session() as s:
            s.add(
                JudgmentRow(
                    cluster_id=judgment.cluster_id,
                    label=judgment.label,
                    difficulty=judgment.difficulty if isinstance(judgment.difficulty, str) else judgment.difficulty.value,
                    quality=judgment.quality,
                    hallucination=int(judgment.hallucination),
                    tool_failure=int(judgment.tool_failure),
                    safety_concern=int(judgment.safety_concern),
                    edge_case=int(judgment.edge_case),
                    reasoning_quality=judgment.reasoning_quality,
                    groundedness=judgment.groundedness,
                    reason=judgment.reason,
                    primary_intent=judgment.primary_intent,
                    failure_mode=judgment.failure_mode,
                )
            )
            await s.commit()

    async def get_judgment(self, cluster_id: int) -> Judgment | None:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT * FROM judgments WHERE cluster_id = :cid"), {"cid": cluster_id}
            )
            row = result.first()
            if not row:
                return None
            return Judgment(
                cluster_id=row.cluster_id,
                label=row.label,
                difficulty=row.difficulty,
                quality=row.quality,
                hallucination=bool(row.hallucination),
                tool_failure=bool(row.tool_failure),
                safety_concern=bool(row.safety_concern),
                edge_case=bool(row.edge_case),
                reasoning_quality=row.reasoning_quality,
                groundedness=row.groundedness,
                reason=row.reason or "",
                primary_intent=row.primary_intent or "",
                failure_mode=row.failure_mode or "",
            )

    async def list_judgments(self) -> list[Judgment]:
        async with self._session() as s:
            result = await s.execute(text("SELECT * FROM judgments"))
            return [
                Judgment(
                    cluster_id=r.cluster_id,
                    label=r.label,
                    difficulty=r.difficulty,
                    quality=r.quality,
                    hallucination=bool(r.hallucination),
                    tool_failure=bool(r.tool_failure),
                    safety_concern=bool(r.safety_concern),
                    edge_case=bool(r.edge_case),
                    reasoning_quality=r.reasoning_quality,
                    groundedness=r.groundedness,
                    reason=r.reason or "",
                    primary_intent=r.primary_intent or "",
                    failure_mode=r.failure_mode or "",
                )
                for r in result.fetchall()
            ]

    # ── Eval Datasets ─────────────────────────────────────────────────

    async def save_eval_dataset(self, dataset: EvalDataset) -> None:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT id FROM eval_datasets WHERE version = :v"), {"v": dataset.version}
            )
            existing = result.first()
            items_json = json.dumps([item.model_dump() for item in dataset.items])
            if existing:
                await s.execute(
                    text("UPDATE eval_datasets SET total_clusters=:tc, new_clusters=:nc, "
                         "removed_clusters=:rc, coverage=:cv, items_json=:ij WHERE version=:v"),
                    {"tc": dataset.total_clusters, "nc": dataset.new_clusters,
                     "rc": dataset.removed_clusters, "cv": dataset.coverage,
                     "ij": items_json, "v": dataset.version},
                )
            else:
                s.add(EvalDatasetRow(
                    version=dataset.version, total_clusters=dataset.total_clusters,
                    new_clusters=dataset.new_clusters, removed_clusters=dataset.removed_clusters,
                    coverage=dataset.coverage, items_json=items_json,
                ))
            await s.commit()

    async def get_eval_dataset(self, version: str) -> EvalDataset | None:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT * FROM eval_datasets WHERE version = :v"), {"v": version}
            )
            row = result.first()
            if not row:
                return None
            items = [EvalItem(**d) for d in json.loads(row.items_json or "[]")]
            return EvalDataset(
                version=row.version, items=items,
                total_clusters=row.total_clusters, new_clusters=row.new_clusters,
                removed_clusters=row.removed_clusters, coverage=row.coverage,
            )

    async def list_eval_datasets(self) -> list[dict[str, Any]]:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT * FROM eval_datasets ORDER BY created_at DESC")
            )
            return [
                {"version": r.version, "total_clusters": r.total_clusters,
                 "new_clusters": r.new_clusters, "removed_clusters": r.removed_clusters,
                 "coverage": r.coverage,
                 "created_at": r.created_at.isoformat() if r.created_at else ""}
                for r in result.fetchall()
            ]

    # ── Regressions ───────────────────────────────────────────────────

    async def save_regression(self, result: RegressionResult) -> None:
        async with self._session() as s:
            s.add(RegressionRow(
                model_a_name=result.model_a.model_name,
                model_b_name=result.model_b.model_name,
                deltas_json=json.dumps(result.deltas),
                summary=result.summary,
                model_a_json=result.model_a.model_dump_json(),
                model_b_json=result.model_b.model_dump_json(),
            ))
            await s.commit()

    async def list_regressions(self) -> list[RegressionResult]:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT * FROM regressions ORDER BY created_at DESC")
            )
            return [
                RegressionResult(
                    model_a=ModelResult.model_validate_json(r.model_a_json),
                    model_b=ModelResult.model_validate_json(r.model_b_json),
                    deltas=json.loads(r.deltas_json or "{}"),
                    summary=r.summary or "",
                    timestamp=r.created_at or datetime.now(UTC),
                )
                for r in result.fetchall()
            ]

    # ── Audit ─────────────────────────────────────────────────────────

    async def log_audit(self, action: str, user: str, details: dict[str, Any] | None = None) -> None:
        async with self._session() as s:
            s.add(AuditLogRow(
                action=action, user_name=user,
                details_json=json.dumps(details or {}),
            ))
            await s.commit()

    async def get_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        async with self._session() as s:
            result = await s.execute(
                text("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT :l"), {"l": limit}
            )
            return [
                {"id": r.id, "action": r.action, "user": r.user_name,
                 "details": json.loads(r.details_json or "{}"),
                 "created_at": r.created_at.isoformat() if r.created_at else ""}
                for r in result.fetchall()
            ]

    # ── Metrics ───────────────────────────────────────────────────────

    async def get_metrics_summary(self) -> dict[str, Any]:
        async with self._session() as s:
            trace_count = (await s.execute(text("SELECT COUNT(*) FROM traces"))).scalar() or 0
            cluster_count = (await s.execute(text("SELECT COUNT(*) FROM clusters"))).scalar() or 0
            edge_count = (await s.execute(
                text("SELECT COUNT(*) FROM clusters WHERE is_edge_case = 1")
            )).scalar() or 0
            judgment_count = (await s.execute(text("SELECT COUNT(*) FROM judgments"))).scalar() or 0
            dataset_count = (await s.execute(text("SELECT COUNT(*) FROM eval_datasets"))).scalar() or 0

            avg_quality = (await s.execute(
                text("SELECT AVG(quality) FROM judgments")
            )).scalar() or 0

            hallucination_count = (await s.execute(
                text("SELECT COUNT(*) FROM judgments WHERE hallucination = 1")
            )).scalar() or 0

            return {
                "total_traces": trace_count,
                "total_clusters": cluster_count,
                "edge_cases": edge_count,
                "judgments": judgment_count,
                "datasets": dataset_count,
                "avg_quality": round(float(avg_quality), 2),
                "hallucination_rate": round(hallucination_count / max(judgment_count, 1), 4),
            }

    # ── Helpers ───────────────────────────────────────────────────────

    def _row_to_trace(self, row: Any) -> Trace:
        return Trace(
            trace_id=row.trace_id,
            timestamp=row.timestamp,
            user_query=row.user_query,
            assistant_response=row.assistant_response,
            latency=row.latency,
            model=row.model,
            tokens=row.tokens,
            feedback=row.feedback,
            metadata=json.loads(row.metadata_json or "{}"),
            content_hash=row.content_hash or "",
        )

    def _row_to_cluster(self, row: Any) -> Cluster:
        return Cluster(
            cluster_id=row.cluster_id,
            trace_ids=json.loads(row.trace_ids_json or "[]"),
            label=row.label or "",
            centroid=json.loads(row.centroid_json or "[]"),
            size=row.size,
            is_edge_case=bool(row.is_edge_case),
            edge_case_types=json.loads(row.edge_case_types_json or "[]"),
            edge_case_confidence=row.edge_case_confidence,
            representative_samples=json.loads(row.representative_samples_json or "[]"),
        )
