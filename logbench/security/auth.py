"""JWT authentication and RBAC."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from enum import StrEnum
from typing import Any

from pydantic import BaseModel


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
    expiry_seconds: int = 3600

    def get_secret(self) -> str:
        return self.secret or os.environ.get("LOGBENCH_JWT_SECRET", "change-me-in-production")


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

    def __init__(self, config: JWTConfig | None = None) -> None:
        self.config = config or JWTConfig()
        self._users: dict[str, dict[str, str]] = {}  # username -> {password_hash, role}

    def register_user(self, username: str, password: str, role: Role = Role.VIEWER) -> None:
        """Register a new user."""
        password_hash = self._hash_password(password)
        self._users[username] = {"password_hash": password_hash, "role": role.value}

    def authenticate(self, username: str, password: str) -> str | None:
        """Authenticate and return JWT token."""
        user = self._users.get(username)
        if not user:
            return None
        if not hmac.compare_digest(user["password_hash"], self._hash_password(password)):
            return None
        return self.create_token(username, Role(user["role"]))

    def create_token(self, username: str, role: Role) -> str:
        """Create a JWT-like token (simplified for portability)."""
        payload = {
            "sub": username,
            "role": role.value,
            "exp": int(time.time()) + self.config.expiry_seconds,
            "iat": int(time.time()),
        }
        payload_b64 = _b64encode(json.dumps(payload).encode())
        signature = hmac.new(
            self.config.get_secret().encode(),
            payload_b64.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"{payload_b64}.{signature}"

    def verify_token(self, token: str) -> User | None:
        """Verify token and return user."""
        try:
            parts = token.split(".")
            if len(parts) != 2:
                return None
            payload_b64, signature = parts

            expected_sig = hmac.new(
                self.config.get_secret().encode(),
                payload_b64.encode(),
                hashlib.sha256,
            ).hexdigest()

            if not hmac.compare_digest(signature, expected_sig):
                return None

            payload = json.loads(_b64decode(payload_b64.encode()))
            if payload.get("exp", 0) < time.time():
                return None

            return User(
                username=payload["sub"],
                role=Role(payload["role"]),
            )
        except Exception:
            return None

    def check_permission(self, user: User, permission: str) -> bool:
        """Check if user has a specific permission."""
        return permission in user.permissions

    def _hash_password(self, password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()


def _b64encode(data: bytes) -> str:
    """URL-safe base64 encode."""
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64decode(data: bytes) -> bytes:
    """URL-safe base64 decode."""
    import base64

    padding = 4 - len(data) % 4
    if padding != 4:
        data += b"=" * padding
    return base64.urlsafe_b64decode(data)
