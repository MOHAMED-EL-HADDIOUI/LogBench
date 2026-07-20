"""Schema validation for evaluation data formats."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

EVAL_ITEM_SCHEMA = {
    "required": ["id", "prompt", "expected_behavior", "label", "difficulty"],
    "optional": ["edge_case", "version", "cluster_id", "source_trace_id"],
    "types": {
        "id": str, "prompt": str, "expected_behavior": str, "label": str,
        "difficulty": str, "edge_case": bool, "version": str,
    },
    "valid_difficulties": {"easy", "medium", "hard", "expert"},
}


class SchemaValidator:
    """Validate evaluation data against schemas."""

    def __init__(self) -> None:
        self.errors: list[dict[str, Any]] = []
        self.warnings: list[str] = []

    def validate_items(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        """Validate a list of eval item dicts."""
        self.errors = []
        self.warnings = []

        for i, item in enumerate(items):
            self._validate_item(item, i)

        return {
            "valid": len(self.errors) == 0,
            "total": len(items),
            "errors": self.errors,
            "warnings": self.warnings,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
        }

    def validate_file(self, path: str | Path) -> dict[str, Any]:
        """Validate a JSONL file."""
        items = []
        p = Path(path)
        if not p.exists():
            return {"valid": False, "errors": [{"error": "File not found"}]}

        with open(p) as f:
            for i, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError as e:
                    self.errors.append({"line": i + 1, "error": f"Invalid JSON: {e}"})

        return self.validate_items(items)

    def _validate_item(self, item: dict[str, Any], index: int) -> None:
        """Validate a single item."""
        for field in EVAL_ITEM_SCHEMA["required"]:
            if field not in item:
                self.errors.append({
                    "index": index, "field": field, "error": f"Missing required field: {field}"
                })
            elif not isinstance(item[field], EVAL_ITEM_SCHEMA["types"].get(field, str)):
                self.errors.append({
                    "index": index, "field": field,
                    "error": f"Wrong type for {field}: expected {EVAL_ITEM_SCHEMA['types'].get(field, str).__name__}"
                })

        # Validate difficulty
        difficulty = item.get("difficulty")
        if difficulty and difficulty not in EVAL_ITEM_SCHEMA["valid_difficulties"]:
            self.warnings.append(f"Item {index}: unknown difficulty '{difficulty}'")

        # Validate prompt not empty
        if not item.get("prompt", "").strip():
            self.errors.append({"index": index, "field": "prompt", "error": "Empty prompt"})

    def validate_conformance(self, items: list[dict[str, Any]], target_format: str = "logbench") -> dict[str, Any]:
        """Validate conformance to a target format."""
        issues = []
        for i, item in enumerate(items):
            if target_format == "logbench":
                if "id" not in item:
                    issues.append({"index": i, "issue": "Missing 'id' field"})
                if "prompt" not in item:
                    issues.append({"index": i, "issue": "Missing 'prompt' field"})
            elif target_format == "langsmith":
                if "inputs" not in item:
                    issues.append({"index": i, "issue": "Missing 'inputs' field"})
                if "outputs" not in item:
                    issues.append({"index": i, "issue": "Missing 'outputs' field"})

        return {
            "conformant": len(issues) == 0,
            "target_format": target_format,
            "issues": issues,
        }
