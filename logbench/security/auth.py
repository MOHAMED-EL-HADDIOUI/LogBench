"""JWT authentication and RBAC.

Security hardening:
- Passwords hashed with PBKDF2-HMAC-SHA256 (600k iterations, per-user salt).
- Tokens are standards-compliant JWT (header.payload.signature), HS256, with
  mandatory `exp` and `iat` claims, unique `jti`.
- The `alg` header is pinned to HS256; any other value (incl. `none`) is
  rejected at verification.
- No default secret: signing/verification raise without LOGBENCH_JWT_SECRET.
  Weak/known-default secrets and short keys produce loud warnings.
- Rotation support: `previous_secrets` verify old tokens but never sign.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from enum import StrEnum
from typing import Any, Sequence

from pydantic import BaseModel

logger = logging.getLogger(__name__)

MIN_SECRET_LENGTH = 32
WEAK_SECRETS = {
    "",
    "changeme",
    "change-me",
    "change-me-in-production",
    "secret",
    "password",
    "test",
    "test-secret",
    "test-secret-key",
}
PBKDF2_ITERATIONS = 600_000
PBKDF2_ALGO = "sha256"
JWT_HEADER = {"alg": "HS256", "typ": "JWT"}


class Role(StrEnum):
    ADMIN = "admin"
    ML_ENGINEER = "ml_engineer"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


ROLE_PERMISSIONS: dict[Role, set[str]] = {
    Role.ADMIN: {"ingest", "cluster", "judge", "generate", "regression", "manage_users", "view_reports", "audit"},
    Role.ML_ENGINEER: {"ingest", "cluster", "judge", "generate", "regression", "view_reports"},
    Role.REVIEWER: {"judge", "view_reports", "approve_labels"},
    Role.VIEWER: {"view_reports"},
}


class JWTConfig(BaseModel):
    secret: str = ""
    algorithm: str = "HS256"
    expiry_seconds: int = 900  # 15 minutes — short-lived access tokens
    # Secrets permitted for verification only, during a rotation window.
    previous_secrets: list[str] = []

    def _resolve_secret(self) -> str:
        value = self.secret or os.environ.get("LOGBENCH_JWT_SECRET", "") or ""
        if not value:
            raise RuntimeError(
                "LOGBENCH_JWT_SECRET is not configured. Set it to a random value of at "
                "least 32 characters or a secrets-manager reference."
            )
        if len(value) < MIN_SECRET_LENGTH:
            logger.warning(
                "JWT secret is shorter than %d characters — use a longer, random secret.",
                MIN_SECRET_LENGTH,
            )
        if value.lower() in WEAK_SECRETS:
            logger.warning("JWT secret looks like a known weak default. Rotate it before production.")
        return value

    def signing_secret(self) -> str:
        return self._resolve_secret()

    def verify_secrets(self) -> Sequence[str]:
        current = self._resolve_secret()
        out: list[str] = [current]
        for prev in self.previous_secrets:
            if prev and prev not in out:
                out.append(prev)
        return out


class User(BaseModel):
    username: str
    role: Role
    permissions: set[str] = set()

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)
        if not self.permissions:
            self.permissions = ROLE_PERMISSIONS.get(self.role, set())


class AuthManager:
    """JWT-based authentication with RBAC."""

    def __init__(self, config: JWTConfig | None = None, user_store: dict[str, dict[str, str]] | None = None) -> None:
        self.config = config or JWTConfig()
        # username -> {"password_hash": str, "role": str}
        self._users: dict[str, dict[str, str]] = user_store or {}

    def register_user(self, username: str, password: str, role: Role = Role.VIEWER) -> None:
        """Register a new user with a PBKDF2 password hash."""
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long")
        self._users[username] = {"password_hash": self._hash_password(password), "role": role.value}

    def authenticate(self, username: str, password: str) -> str | None:
        user = self._users.get(username)
        if not user:
            return None
        if not self._verify_password(password, user["password_hash"]):
            return None
        return self.create_token(username, Role(user["role"]))

    def create_token(self, username: str, role: Role) -> str:
        """Create an HMAC-signed JWT (HS256) with exp/iat/jti claims."""
        now = int(time.time())
        payload = {
            "sub": username,
            "role": role.value,
            "exp": now + self.config.expiry_seconds,
            "iat": now,
            "jti": secrets.token_hex(8),
        }
        header_b64 = _b64url(json.dumps(JWT_HEADER, separators=(",", ":")).encode())
        payload_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode())

        signing_input = f"{header_b64}.{payload_b64}".encode()
        signature = hmac.new(
            self.config.signing_secret().encode("utf-8"),
            signing_input,
            hashlib.sha256,
        ).digest()
        return f"{header_b64}.{payload_b64}.{_b64url(signature)}"

    def verify_token(self, token: str) -> User | None:
        """Verify a JWT and return the user, or None if invalid/expired/unsigned."""
        if not token or not isinstance(token, str):
            return None
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, signature_b64 = parts

        try:
            header = json.loads(_b64url_decode(header_b64.encode()))
            if header.get("alg", "HS256") != "HS256":
                return None  # reject alg:none / other algorithms

            for secret in self.config.verify_secrets():
                signing_input = f"{header_b64}.{payload_b64}".encode()
                expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
                if not hmac.compare_digest(signature_b64, _b64url(expected)):
                    continue
                payload = json.loads(_b64url_decode(payload_b64.encode()))
                if int(payload.get("exp", 0)) < int(time.time()):
                    return None
                return User(username=payload["sub"], role=Role(payload["role"]))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None
        return None

    def check_permission(self, user: User, permission: str) -> bool:
        """Check whether a user has a specific permission."""
        return user is not None and permission in user.permissions

    # ── Password hashing: PBKDF2-HMAC-SHA256 with a per-user salt ───────

    @staticmethod
    def _hash_password(password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(PBKDF2_ALGO, password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
        return f"pbkdf2_{PBKDF2_ALGO}${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"

    @staticmethod
    def _verify_password(password: str, stored: str) -> bool:
        try:
            scheme, iterations, salt_hex, digest_hex = stored.split("$")
            if scheme != f"pbkdf2_{PBKDF2_ALGO}":
                return False
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            n = int(iterations)
        except (ValueError, AttributeError):
            return False
        actual = hashlib.pbkdf2_hmac(PBKDF2_ALGO, password.encode("utf-8"), salt, n)
        return hmac.compare_digest(actual, expected)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(data: bytes) -> bytes:
    padding = -len(data) % 4
    if padding:
        data += b"=" * padding
    return base64.urlsafe_b64decode(data)