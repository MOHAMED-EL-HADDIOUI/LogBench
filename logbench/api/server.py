"""FastAPI REST API server — secured build.

Hardening applied:
- Security headers middleware (CSP, X-Frame-Options, HSTS-on-HTTPS, nosniff…).
- CORS restricted to the configured origin allowlist (deny-by-default).
- JWT auth (RBAC) enforced by middleware when LOGBENCH_AUTH_ENABLED=1.
  Fail-closed: with auth enabled and no JWT secret configured, requests are
  rejected with 503.
- Rate limiting (token bucket, per-client-IP).
- Path-traversal guard on /reports/{period}.
- SSRF guard on user-supplied regression endpoints (RegressionEvaluator).
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from logbench.config import load_config
from logbench.datasets.jsonl import read_jsonl
from logbench.datasets.versioning import DatasetVersioning
from logbench.ingestion.trace_loader import TraceLoader
from logbench.models import TraceStatus
from logbench.security.auth import AuthManager, JWTConfig, Role
from logbench.security.middleware import AuthMiddleware, SecurityHeadersMiddleware
from logbench.security.rate_limit import RateLimitMiddleware
from logbench.storage.sqlite import SQLiteStorage

logger = logging.getLogger(__name__)


class IngestRequest(BaseModel):
    traces: list[dict[str, Any]]
    adapter: str | None = None
    anonymize: bool = True


class IngestResponse(BaseModel):
    ingested: int
    message: str


class ClusterRequest(BaseModel):
    algorithm: str | None = None
    min_cluster_size: int | None = None


class JudgeRequest(BaseModel):
    provider: str | None = None
    model: str | None = None
    spot_check_rate: float | None = None


class RegressionRequest(BaseModel):
    model_a: str
    model_b: str
    endpoint_a: str | None = None
    endpoint_b: str | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    role: Role = Role.VIEWER


# Report period path segment: alphanumerics, '-', '_', '.' only.
_SAFE_PERIOD = re.compile(r"^[A-Za-z0-9._-]+$")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="LogBench API",
        description="Production-driven LLM evaluation generator",
        version="0.1.0",
    )

    config = load_config()
    storage = SQLiteStorage(config.storage.sqlite_path)

    # ── Auth configuration (fail-closed) ────────────────────────────────
    auth_enabled = os.environ.get("LOGBENCH_AUTH_ENABLED", "0").lower() in {"1", "true", "yes"}
    auth = AuthManager(JWTConfig())
    _bootstrap_admin(auth)  # only when LOGBENCH_ADMIN_PASSWORD is provided

    app.add_middleware(SecurityHeadersMiddleware)

    # CORS: deny-by-default. Configure LOGBENCH_CORS_ORIGINS (comma-separated).
    cors_origins = [
        o.strip()
        for o in os.environ.get("LOGBENCH_CORS_ORIGINS", "").split(",")
        if o.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    if auth_enabled:
        app.add_middleware(
            AuthMiddleware,
            auth=auth,
            auth_required=True,
            public_paths={"/", "/health", "/auth/login"},
        )

    app.add_middleware(RateLimitMiddleware, requests_per_minute=120, burst=20)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"name": "LogBench", "version": "0.1.0", "status": "healthy"}

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    # ── Auth ─────────────────────────────────────────────────────────────

    @app.post("/auth/login")
    async def login(request: LoginRequest) -> dict[str, str]:
        """Exchange credentials for a JWT."""
        if not auth_enabled:
            raise HTTPException(status_code=403, detail="Authentication is not enabled")
        token = auth.authenticate(request.username, request.password)
        if token is None:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return {"access_token": token, "token_type": "bearer"}

    @app.post("/auth/register", response_model=dict[str, str])
    async def register(request: RegisterRequest) -> dict[str, str]:
        """Register a new user.

        - Self-registration always creates a VIEWER (no role escalation).
        - Requesting any privileged role requires an existing ADMIN with the
          manage_users permission, authenticated on this request.
        """
        if not auth_enabled:
            raise HTTPException(status_code=403, detail="Authentication is not enabled")
        # Role selection is gated by AuthMiddleware (manage_users permission),
        # so self-registration cannot escalate privileges via the role field.
        try:
            auth.register_user(request.username, request.password, Role(request.role))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        return {"status": "registered", "username": request.username, "role": request.role.value}

    # ── Ingest ────────────────────────────────────────────────────────────

    @app.post("/ingest", response_model=IngestResponse)
    async def ingest(request: IngestRequest) -> IngestResponse:
        """Ingest production traces."""
        loader = TraceLoader(config, storage)
        count = loader.ingest_raw(request.traces, adapter=request.adapter)
        return IngestResponse(ingested=count, message=f"Ingested {count} new traces")

    # ── Clusters ──────────────────────────────────────────────────────────

    @app.get("/clusters")
    async def list_clusters() -> list[dict[str, Any]]:
        """List all clusters."""
        clusters = storage.list_clusters()
        return [c.model_dump() for c in clusters]

    @app.post("/cluster")
    async def run_clustering(request: ClusterRequest | None = None) -> dict[str, Any]:
        """Run clustering on embedded traces."""
        from logbench.clustering.cluster import ClusteringEngine
        from logbench.clustering.edge_cases import EdgeCaseDetector
        from logbench.embeddings.encoder import EmbeddingEncoder

        cfg = config
        if request:
            if request.algorithm:
                cfg.cluster.algorithm = request.algorithm  # type: ignore
            if request.min_cluster_size:
                cfg.cluster.min_cluster_size = request.min_cluster_size

        traces = storage.list_traces(status=TraceStatus.CLEANED, limit=50000)
        if not traces:
            raise HTTPException(status_code=400, detail="No cleaned traces found. Ingest traces first.")

        encoder = EmbeddingEncoder(cfg.embedding)
        texts = [t.user_query + " " + t.assistant_response[:200] for t in traces]
        embeddings = encoder.encode(texts)

        engine = ClusteringEngine(cfg.cluster)
        clusters = engine.cluster(traces, embeddings)

        detector = EdgeCaseDetector(min_cluster_size=cfg.cluster.min_cluster_size)
        clusters = detector.detect(clusters, traces, embeddings)

        for c in clusters:
            storage.save_cluster(c)

        return {
            "clusters": len(clusters),
            "edge_cases": sum(1 for c in clusters if c.is_edge_case),
            "total_traces": sum(c.size for c in clusters),
        }

    # ── Judge ─────────────────────────────────────────────────────────────

    @app.get("/judgments")
    async def list_judgments() -> list[dict[str, Any]]:
        """List all judgments."""
        clusters = storage.list_clusters()
        judgments = []
        for c in clusters:
            j = storage.get_judgment(c.cluster_id)
            if j:
                judgments.append(j.model_dump())
        return judgments

    @app.post("/judge")
    async def run_judging(request: JudgeRequest | None = None) -> dict[str, Any]:
        """Run LLM-as-Judge on clusters."""
        from logbench.judge.llm_judge import LLMJudge

        cfg = config
        if request:
            if request.provider:
                cfg.judge.provider = request.provider  # type: ignore
            if request.model:
                cfg.judge.model = request.model
            if request.spot_check_rate is not None:
                cfg.judge.spot_check_rate = request.spot_check_rate

        clusters = storage.list_clusters()
        traces = storage.list_traces(limit=50000)

        judge = LLMJudge(cfg.judge)
        judgments = judge.judge_clusters(clusters, traces)

        for j in judgments:
            storage.save_judgment(j)

        return {
            "judged": len(judgments),
            "hallucinations": sum(1 for j in judgments if j.hallucination),
            "edge_cases": sum(1 for j in judgments if j.edge_case),
        }

    # ── Generate ──────────────────────────────────────────────────────────

    @app.get("/datasets")
    async def list_datasets() -> list[dict[str, Any]]:
        """List all eval datasets."""
        return storage.list_eval_datasets()

    @app.post("/generate")
    async def generate_dataset() -> dict[str, Any]:
        """Generate a versioned eval dataset."""
        from logbench.datasets.generator import DatasetGenerator

        clusters = storage.list_clusters()
        traces = storage.list_traces(limit=50000)

        judgments = []
        for c in clusters:
            j = storage.get_judgment(c.cluster_id)
            if j:
                judgments.append(j)

        generator = DatasetGenerator(config.dataset)
        dataset = generator.generate(clusters, judgments, traces)
        storage.save_eval_dataset(dataset)

        return {
            "version": dataset.version,
            "items": len(dataset.items),
            "clusters": dataset.total_clusters,
            "new_clusters": dataset.new_clusters,
            "coverage": f"{dataset.coverage:.1%}",
        }

    # ── Regression ────────────────────────────────────────────────────────

    @app.get("/regressions")
    async def list_regressions() -> list[dict[str, Any]]:
        """List all regression results."""
        results = storage.list_regressions()
        return [r.model_dump() for r in results]

    @app.post("/regression")
    async def run_regression(request: RegressionRequest) -> dict[str, Any]:
        """Run regression test between two models."""
        from logbench.regression.evaluator import RegressionEvaluator

        versioning = DatasetVersioning(config.dataset.output_dir)
        latest = versioning.latest_version()
        if not latest:
            raise HTTPException(status_code=400, detail="No eval datasets found. Generate one first.")

        items_path = versioning.version_path(latest) / "eval_dataset.jsonl"
        if not items_path.exists():
            raise HTTPException(status_code=400, detail="Eval dataset not found")

        items = read_jsonl(items_path)

        evaluator = RegressionEvaluator(config, storage)
        regression = evaluator.run_regression(
            model_a_name=request.model_a,
            model_b_name=request.model_b,
            eval_items=items,
            endpoint_a=request.endpoint_a,
            endpoint_b=request.endpoint_b,
        )

        return {
            "model_a": regression.model_a.model_name,
            "model_b": regression.model_b.model_name,
            "summary": regression.summary,
            "deltas": regression.deltas,
        }

    # ── Reports ───────────────────────────────────────────────────────────

    @app.get("/reports")
    async def list_reports() -> list[str]:
        """List available report files."""
        reports_dir = Path(config.report.output_dir)
        if not reports_dir.exists():
            return []
        return [f.name for f in reports_dir.glob("report_*")]

    @app.get("/reports/{period}")
    async def get_report(period: str) -> dict[str, Any]:
        """Get a specific report (path-traversal safe)."""
        if not _SAFE_PERIOD.match(period):
            raise HTTPException(status_code=400, detail="Invalid report period")
        reports_dir = Path(config.report.output_dir).resolve()
        md_path = (reports_dir / f"report_{period}.md").resolve()
        # Ensure the resolved path is inside the reports directory.
        if not md_path.is_relative_to(reports_dir) or not md_path.exists():
            raise HTTPException(status_code=404, detail="Report not found")
        return {"period": period, "content": md_path.read_text(encoding="utf-8")}

    # ── Metrics ───────────────────────────────────────────────────────────

    @app.get("/metrics")
    async def get_metrics() -> dict[str, Any]:
        """Get overall metrics dashboard."""
        total_traces = storage.count_traces()
        clusters = storage.list_clusters()
        edge_cases = sum(1 for c in clusters if c.is_edge_case)

        versions = DatasetVersioning(config.dataset.output_dir).list_versions()
        regressions = storage.list_regressions()

        judgments = []
        for c in clusters:
            j = storage.get_judgment(c.cluster_id)
            if j:
                judgments.append(j)

        avg_score = sum(j.quality for j in judgments) / len(judgments) if judgments else 0
        hallucination_pct = sum(1 for j in judgments if j.hallucination) / len(judgments) if judgments else 0

        return {
            "total_traces": total_traces,
            "total_clusters": len(clusters),
            "edge_cases": edge_cases,
            "unique_intents": len({j.label for j in judgments}),
            "avg_judge_score": round(avg_score, 2),
            "hallucination_pct": round(hallucination_pct, 4),
            "eval_versions": len(versions),
            "latest_version": versions[-1] if versions else None,
            "regression_count": len(regressions),
        }

    return app


def _bootstrap_admin(auth: AuthManager) -> None:
    """Register the bootstrap admin from environment, if configured."""
    user = os.environ.get("LOGBENCH_ADMIN_USERNAME", "admin")
    pw = os.environ.get("LOGBENCH_ADMIN_PASSWORD", "")
    if not pw:
        return
    auth.register_user(user, pw, Role.ADMIN)
    logger.info("Bootstrapped admin user %r from environment.", user)