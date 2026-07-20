"""PII detection and removal from traces."""

from __future__ import annotations

import re

from logbench.models import Trace


class Anonymizer:
    """Remove or mask PII from trace data."""

    EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
    PHONE_PATTERN = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
    IP_PATTERN = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
    SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
    CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
    UUID_PATTERN = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")

    def __init__(self, custom_patterns: dict[str, re.Pattern[str]] | None = None) -> None:
        self.patterns: dict[str, re.Pattern[str]] = {
            "email": self.EMAIL_PATTERN,
            "phone": self.PHONE_PATTERN,
            "ip_address": self.IP_PATTERN,
            "ssn": self.SSN_PATTERN,
            "credit_card": self.CREDIT_CARD_PATTERN,
        }
        if custom_patterns:
            self.patterns.update(custom_patterns)

    def anonymize_trace(self, trace: Trace) -> Trace:
        """Anonymize PII in a single trace."""
        anonymized_query = self._anonymize_text(trace.user_query)
        anonymized_response = self._anonymize_text(trace.assistant_response)

        anonymized_metadata = {}
        for key, value in trace.metadata.items():
            if isinstance(value, str):
                anonymized_metadata[key] = self._anonymize_text(value)
            else:
                anonymized_metadata[key] = value

        return trace.model_copy(
            update={
                "user_query": anonymized_query,
                "assistant_response": anonymized_response,
                "metadata": anonymized_metadata,
            }
        )

    def _anonymize_text(self, text: str) -> str:
        """Replace PII patterns with placeholders."""
        result = text
        for pii_type, pattern in self.patterns.items():
            replacement = f"[{pii_type.upper()}_REDACTED]"
            result = pattern.sub(replacement, result)
        return result

    def detect_pii(self, text: str) -> dict[str, list[str]]:
        """Detect PII in text without replacing. Returns {type: [matches]}."""
        found: dict[str, list[str]] = {}
        for pii_type, pattern in self.patterns.items():
            matches = pattern.findall(text)
            if matches:
                found[pii_type] = matches
        return found
