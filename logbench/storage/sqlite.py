"""SQLite storage for metadata, traces, clusters, and eval datasets."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from typing import Any

from logbench.models import (
    Cluster,
    EvalDataset,
    Judgment,
    ModelResult,
    RegressionResult,
    Trace,
    TraceStatus,
)

Base = declarative_base()


class TraceRow(Base):  # type: ignore[valid-type]
    __tablename__ = "traces"

    trace_id = Column(String, primary_key=True)
    timestamp = Column(DateTime, nullable=False)
    user_query = Column(Text, nullable=False)
    assistant_response = Column(Text, nullable=False)
    latency = Column(Float, default=0.0)
    model = Column(String, default="")
    tokens = Column(Integer, default=0)
    feedback = Column(String, nullable=True)
    metadata_json = Column(Text, default="{}")
    content_hash = Column(String, index=True)
    status = Column(String, default=TraceStatus.RAW.value)
    tenant_id = Column(String, nullable=True, index=True)  # multi-tenancy
    created_at = Column(DateTime, default=datetime.utcnow)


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
    tenant_id = Column(String, nullable=True, index=True)  # multi-tenancy
    created_at = Column(DateTime, default=datetime.utcnow)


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
    tenant_id = Column(String, nullable=True, index=True)  # multi-tenancy
    created_at = Column(DateTime, default=datetime.utcnow)


class EvalDatasetRow(Base):  # type: ignore[valid-type]
    __tablename__ = "eval_datasets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String, nullable=False, unique=True)
    total_clusters = Column(Integer, default=0)
    new_clusters = Column(Integer, default=0)
    removed_clusters = Column(Integer, default=0)
    coverage = Column(Float, default=0.0)
    items_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)


class RegressionRow(Base):  # type: ignore[valid-type]
    __tablename__ = "regressions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_a_name = Column(String, default="")
    model_b_name = Column(String, default="")
    deltas_json = Column(Text, default="{}")
    summary = Column(Text, default="")
    model_a_json = Column(Text, default="{}")
    model_b_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)


class SQLiteStorage:
    """Persistent storage backed by SQLite."""

    def __init__(self, db_path: str = "logbench.db") -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{path}", echo=False)
        Base.metadata.create_all(self.engine)
        self._session_factory = sessionmaker(bind=self.engine)

    def _session(self) -> Session:
        return self._session_factory()

    # ── Traces ────────────────────────────────────────────────────────────

    def upsert_trace(self, trace: Trace, status: TraceStatus = TraceStatus.RAW, tenant_id: str | None = None) -> None:
        with self._session() as s:
            existing = s.get(TraceRow, trace.trace_id)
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
                "tenant_id": tenant_id,
            }
            if existing:
                for k, v in data.items():
                    setattr(existing, k, v)
            else:
                s.add(TraceRow(**data))
            s.commit()

    def get_trace(self, trace_id: str) -> Trace | None:
        with self._session() as s:
            row = s.get(TraceRow, trace_id)
            if not row:
                return None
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

    def list_traces(self, status: TraceStatus | None = None, limit: int = 1000, tenant_id: str | None = None) -> list[Trace]:
        with self._session() as s:
            if status:
                q = text("SELECT * FROM traces WHERE status = :status LIMIT :limit")
                params: dict = {"status": status.value}
            else:
                q = text("SELECT * FROM traces LIMIT :limit")
                params = {}
            params["limit"] = limit
            rows = s.execute(q, params).fetchall()
            return [
                Trace(
                    trace_id=r.trace_id,
                    timestamp=r.timestamp,
                    user_query=r.user_query,
                    assistant_response=r.assistant_response,
                    latency=r.latency,
                    model=r.model,
                    tokens=r.tokens,
                    feedback=r.feedback,
                    metadata=json.loads(r.metadata_json or "{}"),
                    content_hash=r.content_hash or "",
                )
                for r in rows
            ]

    def count_traces(self) -> int:
        with self._session() as s:
            result = s.execute(text("SELECT COUNT(*) FROM traces")).scalar()
            return int(result or 0)

    def get_content_hashes(self) -> set[str]:
        with self._session() as s:
            rows = s.execute(text("SELECT content_hash FROM traces")).fetchall()
            return {r.content_hash for r in rows if r.content_hash}

    def update_trace_status(self, trace_id: str, status: TraceStatus) -> None:
        with self._session() as s:
            s.execute(
                text("UPDATE traces SET status = :status WHERE trace_id = :tid"),
                {"status": status.value, "tid": trace_id},
            )
            s.commit()

    # ── Clusters ──────────────────────────────────────────────────────────

    def save_cluster(self, cluster: Cluster) -> int:
        with self._session() as s:
            row = ClusterRow(
                label=cluster.label,
                trace_ids_json=json.dumps(cluster.trace_ids),
                centroid_json=json.dumps(cluster.centroid),
                size=cluster.size,
                is_edge_case=int(cluster.is_edge_case),
                edge_case_types_json=json.dumps([t.value for t in cluster.edge_case_types]),
                edge_case_confidence=cluster.edge_case_confidence,
                representative_samples_json=json.dumps(cluster.representative_samples),
            )
            s.add(row)
            s.commit()
            s.refresh(row)
            return row.cluster_id  # type: ignore[return-value]

    def list_clusters(self) -> list[Cluster]:
        with self._session() as s:
            rows = s.query(ClusterRow).all()
            return [
                Cluster(
                    cluster_id=r.cluster_id,
                    trace_ids=json.loads(r.trace_ids_json or "[]"),
                    label=r.label or "",
                    centroid=json.loads(r.centroid_json or "[]"),
                    size=r.size,
                    is_edge_case=bool(r.is_edge_case),
                    edge_case_types=json.loads(r.edge_case_types_json or "[]"),
                    edge_case_confidence=r.edge_case_confidence,
                    representative_samples=json.loads(r.representative_samples_json or "[]"),
                )
                for r in rows
            ]

    def get_cluster(self, cluster_id: int) -> Cluster | None:
        with self._session() as s:
            r = s.get(ClusterRow, cluster_id)
            if not r:
                return None
            return Cluster(
                cluster_id=r.cluster_id,
                trace_ids=json.loads(r.trace_ids_json or "[]"),
                label=r.label or "",
                centroid=json.loads(r.centroid_json or "[]"),
                size=r.size,
                is_edge_case=bool(r.is_edge_case),
                edge_case_types=json.loads(r.edge_case_types_json or "[]"),
                edge_case_confidence=r.edge_case_confidence,
                representative_samples=json.loads(r.representative_samples_json or "[]"),
            )

    # ── Judgments ─────────────────────────────────────────────────────────

    def save_judgment(self, judgment: Judgment) -> None:
        with self._session() as s:
            s.add(
                JudgmentRow(
                    cluster_id=judgment.cluster_id,
                    label=judgment.label,
                    difficulty=judgment.difficulty.value,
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
            s.commit()

    def get_judgment(self, cluster_id: int) -> Judgment | None:
        with self._session() as s:
            row = s.query(JudgmentRow).filter_by(cluster_id=cluster_id).first()
            if not row:
                return None
            return Judgment(
                cluster_id=row.cluster_id,
                label=row.label,
                difficulty=row.difficulty,  # type: ignore[arg-type]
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

    def list_judgments(self) -> list[Judgment]:
        with self._session() as s:
            rows = s.query(JudgmentRow).all()
            return [
                Judgment(
                    cluster_id=row.cluster_id,
                    label=row.label,
                    difficulty=row.difficulty,  # type: ignore[arg-type]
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
                for row in rows
            ]

    # ── Eval Datasets ─────────────────────────────────────────────────────

    def save_eval_dataset(self, dataset: EvalDataset) -> None:
        with self._session() as s:
            existing = s.query(EvalDatasetRow).filter_by(version=dataset.version).first()
            items_json = json.dumps([item.model_dump() for item in dataset.items])
            if existing:
                existing.total_clusters = dataset.total_clusters
                existing.new_clusters = dataset.new_clusters
                existing.removed_clusters = dataset.removed_clusters
                existing.coverage = dataset.coverage
                existing.items_json = items_json
            else:
                s.add(
                    EvalDatasetRow(
                        version=dataset.version,
                        total_clusters=dataset.total_clusters,
                        new_clusters=dataset.new_clusters,
                        removed_clusters=dataset.removed_clusters,
                        coverage=dataset.coverage,
                        items_json=items_json,
                    )
                )
            s.commit()

    def list_eval_datasets(self) -> list[dict]:
        with self._session() as s:
            rows = s.query(EvalDatasetRow).order_by(EvalDatasetRow.created_at.desc()).all()
            return [
                {
                    "version": r.version,
                    "total_clusters": r.total_clusters,
                    "new_clusters": r.new_clusters,
                    "removed_clusters": r.removed_clusters,
                    "coverage": r.coverage,
                    "created_at": r.created_at.isoformat() if r.created_at else "",
                }
                for r in rows
            ]

    # ── Regressions ───────────────────────────────────────────────────────

    def save_regression(self, result: RegressionResult) -> None:
        with self._session() as s:
            s.add(
                RegressionRow(
                    model_a_name=result.model_a.model_name,
                    model_b_name=result.model_b.model_name,
                    deltas_json=json.dumps(result.deltas),
                    summary=result.summary,
                    model_a_json=result.model_a.model_dump_json(),
                    model_b_json=result.model_b.model_dump_json(),
                )
            )
            s.commit()

    def list_regressions(self) -> list[RegressionResult]:
        with self._session() as s:
            rows = s.query(RegressionRow).order_by(RegressionRow.created_at.desc()).all()
            results = []
            for r in rows:
                results.append(
                    RegressionResult(
                        model_a=ModelResult.model_validate_json(r.model_a_json),
                        model_b=ModelResult.model_validate_json(r.model_b_json),
                        deltas=json.loads(r.deltas_json or "{}"),
                        summary=r.summary or "",
                        timestamp=r.created_at or datetime.utcnow(),
                    )
                )
            return results

    # ── Metrics ─────────────────────────────────────────────────────────────

    def get_metrics_summary(self) -> dict[str, Any]:
        with self._session() as s:
            trace_count = s.execute(text("SELECT COUNT(*) FROM traces")).scalar() or 0
            cluster_count = s.execute(text("SELECT COUNT(*) FROM clusters")).scalar() or 0
            edge_count = s.execute(
                text("SELECT COUNT(*) FROM clusters WHERE is_edge_case = 1")
            ).scalar() or 0
            judgment_count = s.execute(text("SELECT COUNT(*) FROM judgments")).scalar() or 0
            dataset_count = s.execute(text("SELECT COUNT(*) FROM eval_datasets")).scalar() or 0

            avg_quality_result = s.execute(text("SELECT AVG(quality) FROM judgments")).scalar()
            avg_quality = float(avg_quality_result) if avg_quality_result else 0.0

            hallucination_count = s.execute(
                text("SELECT COUNT(*) FROM judgments WHERE hallucination = 1")
            ).scalar() or 0

            return {
                "total_traces": trace_count,
                "total_clusters": cluster_count,
                "edge_cases": edge_count,
                "judgments": judgment_count,
                "datasets": dataset_count,
                "avg_quality": round(avg_quality, 2),
                "hallucination_rate": round(hallucination_count / max(judgment_count, 1), 4),
            }
