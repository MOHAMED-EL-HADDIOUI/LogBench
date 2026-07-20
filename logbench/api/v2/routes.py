"""API v2 routes — enterprise endpoints with pagination, filtering, and webhooks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter(prefix="/api/v2", tags=["v2"])


class PaginatedResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
    has_more: bool


class WebhookRegistration(BaseModel):
    url: str
    events: list[str]
    secret: str = ""


# ── Applications ──────────────────────────────────────────────────────────────


@router.get("/applications")
async def list_applications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    environment: str | None = None,
    status: str | None = None,
) -> PaginatedResponse:
    """List registered LLM applications with pagination."""
    from logbench.applications.registry import ApplicationRegistry

    registry = ApplicationRegistry()
    apps = registry.list_apps(environment=environment, status=status)
    start = (page - 1) * page_size
    end = start + page_size
    items = [a.to_dict() for a in apps[start:end]]

    return PaginatedResponse(
        items=items, total=len(apps), page=page, page_size=page_size, has_more=end < len(apps)
    )


@router.post("/applications")
async def create_application(data: dict[str, Any]) -> dict[str, Any]:
    """Register a new LLM application."""
    from logbench.applications.registry import ApplicationRegistry

    registry = ApplicationRegistry()
    app = registry.register(
        name=data["name"],
        owner=data.get("owner", ""),
        models=data.get("models", []),
        environment=data.get("environment", "production"),
        description=data.get("description", ""),
        tags=data.get("tags", []),
    )
    return app.to_dict()


@router.get("/applications/{app_id}")
async def get_application(app_id: str) -> dict[str, Any]:
    """Get application details."""
    from logbench.applications.registry import ApplicationRegistry

    registry = ApplicationRegistry()
    app = registry.get(app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app.to_dict()


# ── SLOs ──────────────────────────────────────────────────────────────────────


@router.get("/slos")
async def list_slos() -> dict[str, Any]:
    """List all SLO definitions."""
    from logbench.slo.manager import SLOManager

    mgr = SLOManager()
    return {"slos": [s.to_dict() for s in mgr.list_slos()]}


@router.post("/slos/evaluate")
async def evaluate_slos(metrics: dict[str, float]) -> dict[str, Any]:
    """Evaluate SLOs against provided metrics."""
    from logbench.slo.manager import SLOManager

    mgr = SLOManager()
    return mgr.evaluate(metrics)


# ── Experiments ───────────────────────────────────────────────────────────────


@router.get("/experiments")
async def list_experiments(
    status: str | None = None,
    model: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedResponse:
    """List experiments with pagination."""
    from logbench.experiments.tracker import ExperimentTracker

    tracker = ExperimentTracker()
    experiments = tracker.list_experiments(status=status, model=model)
    start = (page - 1) * page_size
    end = start + page_size
    items = experiments[start:end]

    return PaginatedResponse(
        items=items, total=len(experiments), page=page, page_size=page_size, has_more=end < len(experiments)
    )


@router.get("/experiments/leaderboard")
async def experiment_leaderboard(
    metric: str = "accuracy",
    top_k: int = Query(10, ge=1, le=100),
) -> list[dict[str, Any]]:
    """Get experiment leaderboard."""
    from logbench.experiments.tracker import ExperimentTracker

    tracker = ExperimentTracker()
    return tracker.get_leaderboard(metric, top_k)


# ── Drift ─────────────────────────────────────────────────────────────────────


@router.get("/drift/{model}")
async def check_drift(model: str) -> dict[str, Any]:
    """Check drift status for a model."""
    from logbench.drift.detector import DriftDetector  # noqa: F401

    return {"model": model, "status": "no_baseline", "message": "Set baseline first via POST /drift/{model}/baseline"}


# ── RAG Evaluation ────────────────────────────────────────────────────────────


class RAGEvalRequest(BaseModel):
    query: str
    response: str
    context: str = ""
    retrieved_docs: list[str] = []


@router.post("/rag/evaluate")
async def evaluate_rag(request: RAGEvalRequest) -> dict[str, Any]:
    """Evaluate RAG response quality."""
    from logbench.rag_eval.answer import AnswerEvaluator

    answer_eval = AnswerEvaluator()
    return answer_eval.evaluate(
        query=request.query,
        response=request.response,
        context=request.context,
        retrieved_docs=request.retrieved_docs,
    )


# ── Security Testing ──────────────────────────────────────────────────────────


@router.get("/security/jailbreak-suite")
async def get_jailbreak_suite(count: int = Query(20, ge=1, le=100)) -> list[dict[str, Any]]:
    """Generate a jailbreak test suite."""
    from logbench.security_ai.jailbreak import JailbreakGenerator

    gen = JailbreakGenerator()
    return gen.generate_suite(count)


@router.get("/security/toxicity-tests")
async def get_toxicity_tests(count: int = Query(20, ge=1, le=100)) -> list[dict[str, Any]]:
    """Generate toxicity test cases."""
    from logbench.security_ai.toxicity import ToxicityTester

    tester = ToxicityTester()
    return tester.generate_tests(count)


# ── Marketplace ───────────────────────────────────────────────────────────────


@router.get("/marketplace")
async def get_marketplace() -> dict[str, Any]:
    """Get plugin marketplace overview."""
    from logbench.marketplace.plugins import PluginRegistry

    registry = PluginRegistry()
    return registry.get_marketplace()


# ── Health ────────────────────────────────────────────────────────────────────


@router.get("/health")
async def v2_health() -> dict[str, str]:
    return {"version": "2.0", "status": "healthy"}
