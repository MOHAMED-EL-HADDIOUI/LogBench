"""Data masking and PII protection for governance."""

from __future__ import annotations

import re
from typing import Any


class DataMasker:
    """Mask PII and sensitive data for governance compliance."""

    PATTERNS = {
        "email": (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL]"),
        "phone": (re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[PHONE]"),
        "ssn": (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
        "credit_card": (re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[CARD]"),
        "ip_address": (re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"), "[IP]"),
        "api_key": (re.compile(r"\b(?:sk|pk|api)[_-][A-Za-z0-9]{20,}\b"), "[API_KEY]"),
        "aws_key": (re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), "[AWS_KEY]"),
    }

    def __init__(self, custom_patterns: dict[str, tuple[re.Pattern, str]] | None = None) -> None:
        self.patterns = dict(self.PATTERNS)
        if custom_patterns:
            self.patterns.update(custom_patterns)

    def mask(self, text: str) -> str:
        """Mask all PII in text."""
        result = text
        for pii_type, (pattern, replacement) in self.patterns.items():
            result = pattern.sub(replacement, result)
        return result

    def detect(self, text: str) -> dict[str, list[str]]:
        """Detect PII without masking. Returns {type: [matches]}."""
        found: dict[str, list[str]] = {}
        for pii_type, (pattern, _) in self.patterns.items():
            matches = pattern.findall(text)
            if matches:
                found[pii_type] = matches
        return found

    def mask_dict(self, data: dict[str, Any], fields: list[str] | None = None) -> dict[str, Any]:
        """Mask PII in dictionary values."""
        masked = {}
        for key, value in data.items():
            if isinstance(value, str) and (fields is None or key in fields):
                masked[key] = self.mask(value)
            elif isinstance(value, dict):
                masked[key] = self.mask_dict(value, fields)
            else:
                masked[key] = value
        return masked

    def audit_pii(self, text: str) -> dict[str, Any]:
        """Audit PII presence in text."""
        detected = self.detect(text)
        total_pii = sum(len(v) for v in detected.values())
        return {
            "has_pii": total_pii > 0,
            "total_pii_count": total_pii,
            "pii_types": {k: len(v) for k, v in detected.items()},
            "risk_level": "high" if total_pii > 5 else "medium" if total_pii > 0 else "none",
        }
