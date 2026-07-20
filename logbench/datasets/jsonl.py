"""JSONL read/write utilities for eval datasets."""

from __future__ import annotations

import json
from pathlib import Path

from logbench.models import EvalItem


def write_jsonl(items: list[EvalItem], path: str | Path) -> int:
    """Write eval items to a JSONL file. Returns count written."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as f:
        for item in items:
            f.write(json.dumps(item.model_dump(), ensure_ascii=False) + "\n")
    return len(items)


def read_jsonl(path: str | Path) -> list[EvalItem]:
    """Read eval items from a JSONL file."""
    items = []
    p = Path(path)
    if not p.exists():
        return items
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            items.append(EvalItem(**data))
    return items


def append_jsonl(item: EvalItem, path: str | Path) -> None:
    """Append a single eval item to a JSONL file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(item.model_dump(), ensure_ascii=False) + "\n")
