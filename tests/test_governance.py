"""Tests for data governance."""

import tempfile
from logbench.governance.retention import RetentionPolicy
from logbench.governance.masking import DataMasker


def test_retention_policies():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = RetentionPolicy(tmpdir)
        policies = mgr.list_policies()
        assert "traces" in policies


def test_compliance_check():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = RetentionPolicy(tmpdir)
        result = mgr.check_compliance("traces", "2026-01-01T00:00:00Z")
        assert "compliant" in result


def test_gdpr_deletion():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = RetentionPolicy(tmpdir)
        request = mgr.request_deletion("user_123", "user_data")
        assert request["status"] in ("approved", "pending")


def test_masking():
    masker = DataMasker()
    masked = masker.mask("Email me at user@example.com or call 555-123-4567")
    assert "user@example.com" not in masked
    assert "555-123-4567" not in masked


def test_pii_detection():
    masker = DataMasker()
    detected = masker.detect("My SSN is 123-45-6789 and email is test@x.com")
    assert "ssn" in detected
    assert "email" in detected


def test_audit_pii():
    masker = DataMasker()
    result = masker.audit_pii("Contact user@x.com or call 555-1234")
    assert result["has_pii"] is True
    assert result["risk_level"] in ("medium", "high")
