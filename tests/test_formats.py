"""Tests for format conversion."""

import tempfile
from pathlib import Path

from logbench.formats.converter import FormatConverter
from logbench.formats.validator import SchemaValidator
from logbench.models import EvalItem


def _sample_items():
    return [
        EvalItem(id="e1", prompt="What is Python?", expected_behavior="A programming language", label="info", difficulty="easy"),
        EvalItem(id="e2", prompt="How to sort?", expected_behavior="Use sorted()", label="code", difficulty="medium"),
    ]


def test_to_jsonl_and_back():
    items = _sample_items()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.jsonl"
        count = FormatConverter.to_jsonl(items, path)
        assert count == 2
        loaded = FormatConverter.from_jsonl(path)
        assert len(loaded) == 2
        assert loaded[0].prompt == "What is Python?"


def test_to_csv_and_back():
    items = _sample_items()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.csv"
        count = FormatConverter.to_csv(items, path)
        assert count == 2
        loaded = FormatConverter.from_csv(path)
        assert len(loaded) == 2


def test_to_langsmith_format():
    items = _sample_items()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "langsmith.json"
        count = FormatConverter.to_langsmith(items, path)
        assert count == 2
        loaded = FormatConverter.from_langsmith(path)
        assert len(loaded) == 2
        assert loaded[0].prompt == "What is Python?"


def test_auto_import():
    items = _sample_items()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "auto.jsonl"
        FormatConverter.to_jsonl(items, path)
        loaded = FormatConverter.auto_import(path)
        assert len(loaded) == 2


def test_detect_format():
    assert FormatConverter.detect_format("test.jsonl") == "jsonl"
    assert FormatConverter.detect_format("test.csv") == "csv"
    assert FormatConverter.detect_format("test.parquet") == "parquet"


def test_validator():
    validator = SchemaValidator()
    items = [{"id": "e1", "prompt": "test", "expected_behavior": "response", "label": "l", "difficulty": "easy"}]
    result = validator.validate_items(items)
    assert result["valid"] is True


def test_validator_missing_field():
    validator = SchemaValidator()
    items = [{"id": "e1"}]
    result = validator.validate_items(items)
    assert result["valid"] is False
