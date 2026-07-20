"""Tests for ingestion pipeline."""

from datetime import datetime, timezone
from pathlib import Path

from logbench.ingestion.parser import parse_jsonl, _normalize_trace
from logbench.ingestion.anonymizer import Anonymizer
from logbench.ingestion.trace_loader import TraceLoader
from logbench.models import Trace, TraceStatus


def test_parse_jsonl(tmp_dir):
    import json

    path = tmp_dir / "test.jsonl"
    traces = [
        {"trace_id": "t1", "timestamp": "2026-07-01T10:00:00Z", "user_query": "hello", "assistant_response": "hi"},
        {"trace_id": "t2", "timestamp": "2026-07-01T10:01:00Z", "user_query": "test", "assistant_response": "ok"},
    ]
    with open(path, "w") as f:
        for t in traces:
            f.write(json.dumps(t) + "\n")

    result = list(parse_jsonl(path))
    assert len(result) == 2
    assert result[0].trace_id == "t1"
    assert result[1].trace_id == "t2"


def test_parse_jsonl_missing_file():
    import pytest

    with pytest.raises(FileNotFoundError):
        list(parse_jsonl("/nonexistent/file.jsonl"))


def test_parse_jsonl_empty_lines(tmp_dir):
    import json

    path = tmp_dir / "empty.jsonl"
    with open(path, "w") as f:
        f.write("\n\n")
        f.write(json.dumps({"trace_id": "t1", "timestamp": "2026-07-01T10:00:00Z", "user_query": "q", "assistant_response": "a"}) + "\n")
        f.write("\n")

    result = list(parse_jsonl(path))
    assert len(result) == 1


def test_normalize_trace():
    data = {"trace_id": "t1", "user_query": "hello", "assistant_response": "hi"}
    trace = _normalize_trace(data)
    assert trace.trace_id == "t1"
    assert trace.user_query == "hello"
    assert isinstance(trace.timestamp, datetime)


def test_normalize_trace_timestamp_int():
    data = {"trace_id": "t1", "timestamp": 1719820800, "user_query": "q", "assistant_response": "a"}
    trace = _normalize_trace(data)
    assert isinstance(trace.timestamp, datetime)


def test_anonymizer_email():
    anon = Anonymizer()
    result = anon._anonymize_text("Contact me at user@example.com")
    assert "user@example.com" not in result
    assert "[EMAIL_REDACTED]" in result


def test_anonymizer_phone():
    anon = Anonymizer()
    result = anon._anonymize_text("Call me at 555-123-4567")
    assert "555-123-4567" not in result
    assert "[PHONE_REDACTED]" in result


def test_anonymizer_ip():
    anon = Anonymizer()
    result = anon._anonymize_text("Server at 192.168.1.1")
    assert "192.168.1.1" not in result
    assert "[IP_ADDRESS_REDACTED]" in result


def test_anonymizer_detect_pii():
    anon = Anonymizer()
    found = anon.detect_pii("Email me at test@x.com or call 555-123-4567")
    assert "email" in found
    assert "phone" in found


def test_anonymizer_trace():
    anon = Anonymizer()
    trace = Trace(
        trace_id="t1",
        timestamp=datetime.now(timezone.utc),
        user_query="Email me at user@example.com",
        assistant_response="Call 555-123-4567",
    )
    result = anon.anonymize_trace(trace)
    assert "user@example.com" not in result.user_query
    assert "555-123-4567" not in result.assistant_response


def test_trace_loader_ingest(storage, config, sample_jsonl):
    loader = TraceLoader(config, storage)
    count = loader.ingest(sample_jsonl)
    assert count == 2
    assert storage.count_traces() == 2


def test_trace_loader_dedup(storage, config, sample_jsonl):
    loader = TraceLoader(config, storage)
    loader.ingest(sample_jsonl)
    count = loader.ingest(sample_jsonl)
    assert count == 0
    assert storage.count_traces() == 2


def test_trace_loader_ingest_raw(storage, config):
    loader = TraceLoader(config, storage)
    raw = [
        {"trace_id": "t1", "user_query": "hello", "assistant_response": "hi"},
        {"trace_id": "t2", "user_query": "test", "assistant_response": "ok"},
    ]
    count = loader.ingest_raw(raw)
    assert count == 2
