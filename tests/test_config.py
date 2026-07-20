"""Tests for configuration system."""

from pathlib import Path

from logbench.config import (
    AppConfig,
    ClusterConfig,
    EmbeddingConfig,
    JudgeConfig,
    load_config,
)


def test_default_config():
    config = AppConfig()
    assert config.embedding.model == "all-MiniLM-L6-v2"
    assert config.cluster.algorithm == "hdbscan"
    assert config.judge.provider == "openai"
    assert config.log_level == "INFO"


def test_embedding_config_defaults():
    e = EmbeddingConfig()
    assert e.provider == "sentence-transformers"
    assert e.cache_enabled is True
    assert e.batch_size == 256


def test_judge_config_defaults():
    j = JudgeConfig()
    assert j.provider == "openai"
    assert j.temperature == 0.0
    assert j.spot_check_rate == 0.05


def test_cluster_config_defaults():
    c = ClusterConfig()
    assert c.algorithm == "hdbscan"
    assert c.min_cluster_size == 5
    assert c.use_umap is True


def test_load_config_from_yaml(tmp_dir):
    yaml_path = tmp_dir / "logbench.yaml"
    yaml_path.write_text(
        "embedding:\n"
        "  model: custom-model\n"
        "cluster:\n"
        "  algorithm: kmeans\n"
        "log_level: DEBUG\n"
    )
    config = load_config(yaml_path)
    assert config.embedding.model == "custom-model"
    assert config.cluster.algorithm == "kmeans"
    assert config.log_level == "DEBUG"


def test_load_config_missing_file():
    config = load_config("/nonexistent/path.yaml")
    assert config.embedding.model == "all-MiniLM-L6-v2"  # defaults
