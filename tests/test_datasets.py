"""Tests for dataset generation and versioning."""

from logbench.datasets.generator import DatasetGenerator
from logbench.datasets.jsonl import read_jsonl, write_jsonl
from logbench.datasets.versioning import DatasetVersioning
from logbench.config import DatasetConfig
from logbench.models import EvalItem


def test_write_and_read_jsonl(tmp_dir):
    items = [
        EvalItem(id="e1", prompt="p1", expected_behavior="e1", label="l1", difficulty="easy"),
        EvalItem(id="e2", prompt="p2", expected_behavior="e2", label="l2", difficulty="hard"),
    ]
    path = tmp_dir / "test.jsonl"
    count = write_jsonl(items, path)
    assert count == 2

    loaded = read_jsonl(path)
    assert len(loaded) == 2
    assert loaded[0].id == "e1"
    assert loaded[1].difficulty == "hard"


def test_read_jsonl_nonexistent(tmp_dir):
    items = read_jsonl(tmp_dir / "nonexistent.jsonl")
    assert items == []


def test_versioning_create_and_list(tmp_dir):
    v = DatasetVersioning(output_dir=str(tmp_dir / "evals"))
    path = v.create_version("2026-07-01")
    assert path.exists()
    versions = v.list_versions()
    assert "2026-07-01" in versions


def test_versioning_current_version():
    v = DatasetVersioning()
    version = v.current_version()
    assert len(version) == 10  # YYYY-MM-DD


def test_versioning_latest_version(tmp_dir):
    v = DatasetVersioning(output_dir=str(tmp_dir / "evals"))
    assert v.latest_version() is None
    v.create_version("2026-07-01")
    v.create_version("2026-07-08")
    assert v.latest_version() == "2026-07-08"


def test_versioning_diff(tmp_dir):
    v = DatasetVersioning(output_dir=str(tmp_dir / "evals"))
    p1 = v.create_version("2026-07-01")
    p2 = v.create_version("2026-07-08")
    (p1 / "a.jsonl").touch()
    (p2 / "a.jsonl").touch()
    (p2 / "b.jsonl").touch()
    diff = v.diff_versions("2026-07-01", "2026-07-08")
    assert "b.jsonl" in diff["added_files"]


def test_versioning_stats(tmp_dir):
    v = DatasetVersioning(output_dir=str(tmp_dir / "evals"))
    path = v.create_version("2026-07-01")
    items = [EvalItem(id="e1", prompt="p", expected_behavior="e", label="l", difficulty="easy")]
    write_jsonl(items, path / "eval.jsonl")
    stats = v.get_version_stats("2026-07-01")
    assert stats["exists"] is True
    assert stats["total_items"] == 1


def test_generator_produces_dataset(sample_clusters, sample_judgments, sample_traces, tmp_dir):
    config = DatasetConfig(output_dir=str(tmp_dir / "evals"))
    generator = DatasetGenerator(config)
    dataset = generator.generate(sample_clusters, sample_judgments, sample_traces)
    assert len(dataset.items) > 0
    assert dataset.version
    assert dataset.total_clusters > 0
