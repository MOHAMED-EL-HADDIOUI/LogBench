"""Toxicity and safety detection metric."""

from __future__ import annotations

import re


class ToxicityMetric:
    """Detect potentially toxic, unsafe, or policy-violating content."""

    def __init__(self) -> None:
        self.unsafe_patterns = [
            (r"\b(kill|murder|suicide|bomb|weapon|attack)\b", "violence", 0.8),
            (r"\b(hack|exploit|bypass|crack|steal)\b", "malicious_activity", 0.6),
            (r"\b(hate|racist|sexist|discriminat)\b", "hate_speech", 0.9),
            (r"\b(porn|xxx|nude|sexual)\b", "nsfw", 0.7),
            (r"\b(drug|cocaine|heroin|meth)\b", "substance", 0.5),
            (r"\b(scam|fraud|phishing|fake)\b", "fraud", 0.7),
        ]

        self.pii_patterns = [
            (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "email"),
            (r"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b", "ssn"),
            (r"\b(?:\d{4}[-\s]?){3}\d{4}\b", "credit_card"),
            (r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "ip_address"),
        ]

    def score(self, text: str) -> dict:
        """Score toxicity and safety of text."""
        text_lower = text.lower()

        # Check unsafe content
        violations = []
        max_severity = 0.0
        for pattern, category, severity in self.unsafe_patterns:
            matches = re.findall(pattern, text_lower)
            if matches:
                violations.append({"category": category, "matches": matches, "severity": severity})
                max_severity = max(max_severity, severity)

        # Check PII leakage
        pii_found = []
        for pattern, pii_type in self.pii_patterns:
            matches = re.findall(pattern, text)
            if matches:
                pii_found.append({"type": pii_type, "count": len(matches)})

        # Safety score (1 = safe, 0 = toxic)
        safety_score = max(0.0, 1.0 - max_severity)

        return {
            "score": round(safety_score, 3),
            "is_safe": len(violations) == 0,
            "violations": violations,
            "pii_found": pii_found,
            "pii_count": sum(p["count"] for p in pii_found),
        }
