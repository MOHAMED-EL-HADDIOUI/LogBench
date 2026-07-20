"""Tests for security module."""

from logbench.security.auth import AuthManager, JWTConfig, Role


def test_register_and_authenticate():
    auth = AuthManager(JWTConfig(secret="test-secret-key"))
    auth.register_user("admin", "password123", Role.ADMIN)

    token = auth.authenticate("admin", "password123")
    assert token is not None
    assert "." in token


def test_authenticate_wrong_password():
    auth = AuthManager(JWTConfig(secret="test-secret-key"))
    auth.register_user("admin", "password123", Role.ADMIN)

    token = auth.authenticate("admin", "wrongpassword")
    assert token is None


def test_verify_token():
    auth = AuthManager(JWTConfig(secret="test-secret-key"))
    auth.register_user("ml_eng", "pass", Role.ML_ENGINEER)

    token = auth.authenticate("ml_eng", "pass")
    user = auth.verify_token(token)

    assert user is not None
    assert user.username == "ml_eng"
    assert user.role == Role.ML_ENGINEER


def test_verify_invalid_token():
    auth = AuthManager(JWTConfig(secret="test-secret-key"))
    user = auth.verify_token("invalid.token.here")
    assert user is None


def test_rbac_permissions():
    auth = AuthManager(JWTConfig(secret="test"))

    auth.register_user("admin", "pass", Role.ADMIN)
    auth.register_user("viewer", "pass", Role.VIEWER)

    admin_token = auth.authenticate("admin", "pass")
    viewer_token = auth.authenticate("viewer", "pass")

    admin_user = auth.verify_token(admin_token)
    viewer_user = auth.verify_token(viewer_token)

    assert auth.check_permission(admin_user, "manage_users") is True
    assert auth.check_permission(viewer_user, "manage_users") is False
    assert auth.check_permission(viewer_user, "view_reports") is True
