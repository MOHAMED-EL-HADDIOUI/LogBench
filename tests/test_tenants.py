"""Tests for multi-tenant architecture."""

import tempfile
from logbench.tenants.manager import TenantManager


def test_create_tenant():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = TenantManager(tmpdir)
        tenant = mgr.create_tenant("Acme Corp", plan="pro", owner="admin@acme.com")
        assert tenant["name"] == "Acme Corp"
        assert tenant["plan"] == "pro"


def test_quota_check():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = TenantManager(tmpdir)
        tenant = mgr.create_tenant("Test", plan="free")
        result = mgr.check_quota(tenant["id"], "traces")
        assert result["allowed"] is True
        assert result["limit"] == 10_000


def test_quota_enforcement():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = TenantManager(tmpdir)
        tenant = mgr.create_tenant("Test", plan="free")
        # Use up quota
        for _ in range(10_000):
            mgr.update_usage(tenant["id"], "traces")
        # Should fail
        assert mgr.update_usage(tenant["id"], "traces") is False


def test_api_keys():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = TenantManager(tmpdir)
        tenant = mgr.create_tenant("Test")
        key = mgr.create_api_key(tenant["id"], "prod")
        assert key.startswith("lb_")
        assert mgr.validate_api_key(key) == tenant["id"]
        assert mgr.validate_api_key("invalid") is None


def test_upgrade_plan():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = TenantManager(tmpdir)
        tenant = mgr.create_tenant("Test", plan="free")
        mgr.upgrade_plan(tenant["id"], "enterprise")
        updated = mgr.get_tenant(tenant["id"])
        assert updated["plan"] == "enterprise"
        assert updated["quotas"]["traces"] == 10_000_000
