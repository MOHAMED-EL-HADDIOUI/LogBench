"""Configuration via YAML + environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class EmbeddingConfig(BaseSettings):
    model: str = "all-MiniLM-L6-v2"
    provider: Literal["sentence-transformers", "openai", "bge"] = "sentence-transformers"
    openai_model: str = "text-embedding-3-small"
    cache_enabled: bool = True
    batch_size: int = 256


class JudgeConfig(BaseSettings):
    model: str = "gpt-4o-mini"
    provider: Literal["openai", "claude", "gemini", "deepseek", "local"] = "openai"
    temperature: float = 0.0
    max_tokens: int = 2048
    spot_check_rate: float = 0.05
    max_cluster_samples: int = 20
    # Seed for the deterministic cluster sampling (reproducible judge runs).
    seed: int | None = None


class ClusterConfig(BaseSettings):
    algorithm: Literal["kmeans", "hdbscan", "agglomerative"] = "hdbscan"
    min_cluster_size: int = 5
    n_clusters: int | None = None
    use_umap: bool = True
    umap_n_neighbors: int = 15
    umap_n_components: int = 5
    min_samples: int = 3
    # Seed used by UMAP / KMeans; set for reproducible clustering runs.
    random_state: int = 42


class DatasetConfig(BaseSettings):
    version_format: str = "%Y-%m-%d"
    output_dir: str = "evals"
    min_samples_per_cluster: int = 2
    max_samples_per_cluster: int = 50


class RegressionConfig(BaseSettings):
    metrics: list[str] = Field(
        default_factory=lambda: [
            "accuracy",
            "judge_score",
            "latency",
            "cost",
            "hallucination_rate",
        ]
    )
    threshold_delta: float = 0.05


class ReportConfig(BaseSettings):
    formats: list[str] = Field(default_factory=lambda: ["markdown", "html", "json"])
    include_charts: bool = True
    output_dir: str = "reports"


class StorageConfig(BaseSettings):
    sqlite_path: str = "logbench.db"
    vector_store: Literal["faiss", "chroma", "qdrant"] = "faiss"
    vector_store_path: str = "vector_store"
    chroma_collection: str = "logbench"


class AppConfig(BaseSettings):
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    judge: JudgeConfig = Field(default_factory=JudgeConfig)
    cluster: ClusterConfig = Field(default_factory=ClusterConfig)
    dataset: DatasetConfig = Field(default_factory=DatasetConfig)
    regression: RegressionConfig = Field(default_factory=RegressionConfig)
    report: ReportConfig = Field(default_factory=ReportConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    log_level: str = "INFO"


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """Load config from YAML file, falling back to defaults + env vars."""
    data: dict = {}
    path = Path(config_path) if config_path else Path("logbench.yaml")
    if path.exists():
        with open(path) as f:
            data = yaml.safe_load(f) or {}

    env_prefix = "LOGBENCH_"
    for key, value in os.environ.items():
        if key.startswith(env_prefix):
            parts = key[len(env_prefix) :].lower().split("_")
            d = data
            for part in parts[:-1]:
                d = d.setdefault(part, {})
            d[parts[-1]] = value

    return AppConfig(**data)
