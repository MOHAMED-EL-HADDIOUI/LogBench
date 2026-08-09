"""Tests for SSRF validation and security hardening."""

from __future__ import annotations

import pytest

from logbench.security.ssrf import SSRFValidationError, validate_url

PUBLIC_URLS = [
    "https://api.openai.com/v1/chat/completions",
    "http://example.com:8080/path",
    "https://example.org/x?y=1",
]


class TestValidateUrl:
    @pytest.mark.parametrize("url", PUBLIC_URLS)
    def test_public_urls_accepted(self, url: str) -> None:
        # Public hosts pass validation (may attempt DNS at import time only).
        # We assert the function returns a dict or raises only for private.
        try:
            result = validate_url(url)
            assert "hostname" in result
        except SSRFValidationError:
            pytest.fail(f"Public URL {url} should not be blocked")

    @pytest.mark.parametrize(
        "url",
        [
            "http://169.254.169.254/latest/meta-data/",
            "http://127.0.0.1:8000/admin",
            "http://localhost:8000",
            "http://10.0.0.5/api",
            "http://192.168.1.1/",
            "http://[::1]:8080/",
            "file:///etc/passwd",
            "ftp://example.com/file",
            "http://user:pass@example.com/",
        ],
    )
    def test_private_and_bad_schemes_blocked(self, url: str) -> None:
        with pytest.raises(SSRFValidationError):
            validate_url(url)

    def test_missing_url(self) -> None:
        with pytest.raises(SSRFValidationError):
            validate_url("")

    def test_non_string(self) -> None:
        with pytest.raises(SSRFValidationError):
            validate_url(None)  # type: ignore[arg-type]