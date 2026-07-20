"""Tests for security certification."""

from logbench.security_cert.certifier import SecurityCertifier


def test_sbom_generation():
    certifier = SecurityCertifier()
    result = certifier.generate_sbom()
    assert "passed" in result


def test_secret_scan():
    certifier = SecurityCertifier()
    result = certifier.scan_secrets()
    assert "passed" in result
    assert result["scanned_files"] > 0


def test_owasp_tests():
    certifier = SecurityCertifier()
    result = certifier.run_owasp_llm_tests()
    assert result["passed"] is True
    assert result["jailbreak_tests"] > 0


def test_report_generation():
    certifier = SecurityCertifier()
    certifier.run_full_certification()
    report = certifier.generate_report()
    assert "Security Certification Report" in report
