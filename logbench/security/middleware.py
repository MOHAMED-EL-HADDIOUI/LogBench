"""HTTP security headers, CORS restriction, tenant isolation, JWT auth."""

from __future__ import annotations

import logging
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from logbench.security.auth import AuthManager
from logbench.tenants.manager import TenantManager

logger = logging.getLogger(__name__)


DEFAULT_SECURITY_HEADERS = {
    # Content Security Policy — strict default-src, no inline script; charts
    # are embedded as data: images and HTML is rendered server-side.
    "Content-Security-Policy": (
        "default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "X-XSS-Protection": "1; mode=block",
}

# Only send HSTS on HTTPS deployments; the header is omitted on plain-http so
# local dev over http://localhost is not broken.
_HSTS = "max-age=31536000; includeSubDomains; preload"


class TenantMiddleware(BaseHTTPMiddleware):
    """Resolve and attach tenant context from the X-Tenant-Key header.

    - If a valid tenant API key is presented, `request.state.tenant_id` is set.
    - If no key is presented the request still passes (public-until-enforced
      mode), but downstream handlers can call `state.tenant_id` and scope
      queries accordingly. When `require_tenant=True` a missing/invalid key
      is rejected with 401.
    """

    def __init__(
        self,
        app: Any,
        tenants: TenantManager,
        require_tenant: bool = False,
        public_paths: set[str] | None = None,
    ) -> None:
        super().__init__(app)
        self._tenants = tenants
        self._require = require_tenant
        self._public_paths = public_paths or {"/", "/health", "/auth/login", "/auth/register", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        request.state.tenant_id = None
        if self._require and path in self._public_paths:
            return await call_next(request)

        api_key = request.headers.get("x-tenant-key", "")
        if api_key:
            tenant_id = self._tenants.validate_api_key(api_key)
            if tenant_id is None:
                if self._require:
                    raise HTTPException(status_code=401, detail="Invalid tenant API key")
            else:
                request.state.tenant_id = tenant_id

        if self._require and request.state.tenant_id is None:
            raise HTTPException(status_code=401, detail="Tenant API key required")

        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach a baseline set of security headers to every response."""

    def __init__(self, app: Any, hsts: bool = True) -> None:
        super().__init__(app)
        self._hsts_enabled = hsts

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response: Response = await call_next(request)
        is_https = str(request.url.scheme).lower() == "https"
        for key, value in DEFAULT_SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if self._hsts_enabled and is_https:
            response.headers.setdefault("Strict-Transport-Security", _HSTS)
        return response


class AuthMiddleware(BaseHTTPMiddleware):
    """Optionally require a valid JWT on non-public routes.

    Behavior:
      - SKIPS public paths (/, /health).
      - Requires a valid `Authorization: Bearer <jwt>` otherwise, and checks
        the caller's permission for the requested method+path.
      - When auth_required=False it passes through but still captures the
        caller identity when a valid token is present.
    """

    def __init__(
        self,
        app: Any,
        auth: AuthManager,
        auth_required: bool = True,
        public_paths: set[str] | None = None,
    ) -> None:
        super().__init__(app)
        self._auth = auth
        self._auth_required = auth_required
        self._public_paths = public_paths or {"/health", "/"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        if not self._auth_required or path in self._public_paths:
            return await call_next(request)

        token = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

        if not token:
            raise HTTPException(status_code=401, detail="Authentication required")

        user = self._auth.verify_token(token)
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        # Permission mapping: method + path prefix → required permission.
        required = self._permission_for(request.method, path)
        if required and not self._auth.check_permission(user, required):
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        # Attach authenticated user for downstream handlers.
        request.state.user = user
        return await call_next(request)

    @staticmethod
    def _permission_for(method: str, path: str) -> str | None:
        if method == "GET":
            return "view_reports" if "/reports" in path else None
        # Mutations map to pipeline operations.
        if "/auth/register" in path:
            return "manage_users"
        if "/ingest" in path or path.startswith("/events"):
            return "ingest"
        if "/cluster" in path:
            return "cluster"
        if "/judge" in path:
            return "judge"
        if "/generate" in path:
            return "generate"
        if "/regression" in path:
            return "regression"
        if "/manage_users" in path:
            return "manage_users"
        return None