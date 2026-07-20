"""Tests for SLO Manager."""

import tempfile
from logbench.slo.manager import SLOManager, SLODefinition


def test_default_slos():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = SLOManager(tmpdir)
        slos = mgr.list_slos()
        assert len(slos) > 0


def test_add_custom_slo():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = SLOManager(tmpdir)
        mgr.add_slo(SLODefinition("custom_metric", "custom", 0.9, "gte"))
        slos = mgr.list_slos()
        assert any(s.name == "custom_metric" for s in slos)


def test_evaluate_pass():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = SLOManager(tmpdir)
        result = mgr.evaluate({"avg_quality": 9.0, "hallucination_rate": 0.02})
        assert result["status"] == "PASS"


def test_evaluate_fail():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = SLOManager(tmpdir)
        result = mgr.evaluate({"avg_quality": 2.0, "hallucination_rate": 0.3})
        assert result["status"] == "FAIL"
        assert result["breached"] > 0


def test_violations():
    with tempfile.TemporaryDirectory() as tmpdir:
        mgr = SLOManager(tmpdir)
        mgr.evaluate({"hallucination_rate": 0.2})
        violations = mgr.get_violations()
        assert len(violations) > 0
