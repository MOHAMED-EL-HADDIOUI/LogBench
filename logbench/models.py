"""Shared Pydantic v2 data models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

# ── Trace models ──────────────────────────────────────────────────────────────


class Trace(BaseModel):
    trace_id: str
    timestamp: datetime
    user_query: str
    assistant_response: str
    latency: float = 0.0
    model: str = ""
    tokens: int = 0
    feedback: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""


class TraceStatus(StrEnum):
    RAW = "raw"
    CLEANED = "cleaned"
    EMBEDDED = "embedded"
    CLUSTERED = "clustered"
    JUDGED = "judged"


# ── Embedding models ──────────────────────────────────────────────────────────


class EmbeddingRecord(BaseModel):
    trace_id: str
    vector: list[float]
    model: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ── Cluster models ────────────────────────────────────────────────────────────


class EdgeCaseType(StrEnum):
    SMALL_CLUSTER = "small_cluster"
    NEGATIVE_FEEDBACK = "negative_feedback"
    HIGH_LATENCY = "high_latency"
    TOOL_FAILURE = "tool_failure"
    HALLUCINATION = "hallucination"
    LONG_PROMPT = "long_prompt"
    SHORT_PROMPT = "short_prompt"
    OUTLIER = "outlier"
    RARE_INTENT = "rare_intent"


class Cluster(BaseModel):
    cluster_id: int
    trace_ids: list[str]
    label: str = ""
    centroid: list[float] = Field(default_factory=list)
    size: int = 0
    is_edge_case: bool = False
    edge_case_types: list[EdgeCaseType] = Field(default_factory=list)
    edge_case_confidence: float = 0.0
    representative_samples: list[str] = Field(default_factory=list)


# ── Judge models ──────────────────────────────────────────────────────────────


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXPERT = "expert"


class Judgment(BaseModel):
    cluster_id: int
    label: str
    difficulty: Difficulty
    quality: int = Field(ge=1, le=10)
    hallucination: bool = False
    tool_failure: bool = False
    safety_concern: bool = False
    edge_case: bool = False
    reasoning_quality: int = Field(default=5, ge=1, le=10)
    groundedness: int = Field(default=5, ge=1, le=10)
    reason: str = ""
    primary_intent: str = ""
    failure_mode: str = ""


# ── Dataset models ────────────────────────────────────────────────────────────


class EvalItem(BaseModel):
    id: str
    prompt: str
    expected_behavior: str
    label: str
    difficulty: Difficulty
    edge_case: bool = False
    version: str = ""
    cluster_id: int = 0
    source_trace_id: str = ""


class EvalDataset(BaseModel):
    version: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    items: list[EvalItem] = Field(default_factory=list)
    total_clusters: int = 0
    new_clusters: int = 0
    removed_clusters: int = 0
    coverage: float = 0.0


# ── Regression models ─────────────────────────────────────────────────────────


class ModelResult(BaseModel):
    model_name: str
    accuracy: float = 0.0
    judge_score: float = 0.0
    avg_latency: float = 0.0
    avg_cost: float = 0.0
    hallucination_rate: float = 0.0
    safety_failure_rate: float = 0.0
    tool_success_rate: float = 0.0
    pass_rate: float = 0.0
    total_evals: int = 0


class RegressionResult(BaseModel):
    model_a: ModelResult
    model_b: ModelResult
    deltas: dict[str, float] = Field(default_factory=dict)
    summary: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Report models ─────────────────────────────────────────────────────────────


class Report(BaseModel):
    title: str
    period: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    total_traces: int = 0
    unique_intents: int = 0
    total_clusters: int = 0
    edge_cases: int = 0
    coverage: float = 0.0
    avg_judge_score: float = 0.0
    failure_rate: float = 0.0
    hallucination_pct: float = 0.0
    dataset_growth: list[dict[str, Any]] = Field(default_factory=list)
    regression_history: list[RegressionResult] = Field(default_factory=list)
    cluster_distribution: dict[str, int] = Field(default_factory=dict)
    difficulty_distribution: dict[str, int] = Field(default_factory=dict)
    sections: dict[str, str] = Field(default_factory=dict)
