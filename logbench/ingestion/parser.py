"""Parse various log formats into normalized Trace objects."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from logbench.models import Trace


def parse_jsonl(file_path: str | Path) -> Iterator[Trace]:
    """Parse a JSONL file of production traces."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Log file not found: {path}")

    with open(path) as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
                yield _normalize_trace(data)
            except json.JSONDecodeError:
                continue


def _normalize_trace(data: dict[str, Any]) -> Trace:
    """Normalize raw log data into a Trace object."""
    timestamp = data.get("timestamp", "")
    if isinstance(timestamp, str):
        try:
            ts = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            ts = datetime.now(UTC)
    elif isinstance(timestamp, (int, float)):
        ts = datetime.fromtimestamp(timestamp, tz=UTC)
    else:
        ts = datetime.now(UTC)

    query = data.get("user_query") or data.get("query") or data.get("input") or ""
    response = (
        data.get("assistant_response")
        or data.get("response")
        or data.get("output")
        or data.get("completion")
        or ""
    )

    return Trace(
        trace_id=str(data.get("trace_id") or data.get("id") or data.get("request_id", "")),
        timestamp=ts,
        user_query=str(query),
        assistant_response=str(response),
        latency=float(data.get("latency", 0) or data.get("duration", 0)),
        model=str(data.get("model", "")),
        tokens=int(data.get("tokens", 0) or data.get("total_tokens", 0)),
        feedback=data.get("feedback"),
        metadata=data.get("metadata") or {},
    )


# ── Adapter formats ───────────────────────────────────────────────────────────


def parse_openai_trace(data: dict[str, Any]) -> Trace:
    """Parse OpenAI Responses API trace format."""
    return _normalize_trace(
        {
            "trace_id": data.get("id", ""),
            "timestamp": data.get("created_at", ""),
            "user_query": _extract_openai_input(data),
            "assistant_response": _extract_openai_output(data),
            "model": data.get("model", ""),
            "tokens": _extract_openai_tokens(data),
            "metadata": data.get("metadata") or {},
        }
    )


def parse_langsmith_trace(data: dict[str, Any]) -> Trace:
    """Parse LangSmith run format."""
    inputs = data.get("inputs") or {}
    outputs = data.get("outputs") or {}
    return _normalize_trace(
        {
            "trace_id": data.get("id", ""),
            "timestamp": data.get("start_time", ""),
            "user_query": str(inputs.get("input") or inputs.get("query", "")),
            "assistant_response": str(outputs.get("output") or outputs.get("response", "")),
            "model": data.get("extra", {}).get("model_name", ""),
            "latency": data.get("total_tokens", 0),
            "metadata": data.get("extra") or {},
        }
    )


def parse_helicone_trace(data: dict[str, Any]) -> Trace:
    """Parse Helicone log format."""
    return _normalize_trace(
        {
            "trace_id": data.get("request_id", ""),
            "timestamp": data.get("created_at", ""),
            "user_query": data.get("request_body", {}).get("messages", [{}])[-1].get("content", ""),
            "assistant_response": data.get("response_body", {}).get("choices", [{}])[0]
            .get("message", {})
            .get("content", ""),
            "model": data.get("model", ""),
            "tokens": data.get("usage", {}).get("total_tokens", 0),
            "latency": data.get("response_duration_ms", 0),
            "metadata": {},
        }
    )


def parse_langfuse_trace(data: dict[str, Any]) -> Trace:
    """Parse LangFuse trace format."""
    return _normalize_trace(
        {
            "trace_id": data.get("id", ""),
            "timestamp": data.get("timestamp", ""),
            "user_query": data.get("input", ""),
            "assistant_response": data.get("output", ""),
            "model": data.get("model", ""),
            "tokens": data.get("usage", {}).get("total", 0),
            "metadata": data.get("metadata") or {},
        }
    )


def parse_phoenix_trace(data: dict[str, Any]) -> Trace:
    """Parse Arize Phoenix trace format."""
    attributes = data.get("attributes") or {}
    return _normalize_trace(
        {
            "trace_id": data.get("context", {}).get("trace_id", ""),
            "timestamp": data.get("start_time", ""),
            "user_query": attributes.get("input", ""),
            "assistant_response": attributes.get("output", ""),
            "model": attributes.get("model_name", ""),
            "metadata": attributes.get("metadata") or {},
        }
    )


def _extract_openai_input(data: dict[str, Any]) -> str:
    """Extract user query from OpenAI input field."""
    inp = data.get("input", "")
    if isinstance(inp, str):
        return inp
    if isinstance(inp, list):
        for msg in reversed(inp):
            if msg.get("role") == "user":
                return msg.get("content", "")
    return ""


def _extract_openai_output(data: dict[str, Any]) -> str:
    """Extract assistant response from OpenAI output field."""
    out = data.get("output", "")
    if isinstance(out, str):
        return out
    if isinstance(out, list):
        for item in out:
            if item.get("type") == "message":
                content = item.get("content", [])
                if isinstance(content, list):
                    for c in content:
                        if c.get("type") == "output_text":
                            return c.get("text", "")
                return str(content)
    return ""


def _extract_openai_tokens(data: dict[str, Any]) -> int:
    """Extract token count from OpenAI usage field."""
    usage = data.get("usage", {})
    return usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
