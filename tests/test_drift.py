"""Tests for drift detection."""

from logbench.drift.detector import DriftDetector
from logbench.drift.statistics import KL_divergence, JS_divergence, cosine_similarity, PSI
from logbench.models import Judgment


def test_drift_detector_no_baseline():
    detector = DriftDetector()
    result = detector.detect_drift("model_a", [])
    assert result["drifted"] is False


def test_drift_detector_with_baseline():
    detector = DriftDetector()

    baseline_judgments = [
        Judgment(cluster_id=i, label="test", difficulty="easy", quality=8)
        for i in range(10)
    ]
    detector.set_baseline("model_a", baseline_judgments)

    # Same quality — no drift
    current_judgments = [
        Judgment(cluster_id=i, label="test", difficulty="easy", quality=8)
        for i in range(10)
    ]
    result = detector.detect_drift("model_a", current_judgments)
    assert result["drifted"] is False


def test_drift_detector_quality_drop():
    detector = DriftDetector(quality_threshold=0.5)

    baseline_judgments = [
        Judgment(cluster_id=i, label="test", difficulty="easy", quality=9)
        for i in range(10)
    ]
    detector.set_baseline("model_a", baseline_judgments)

    current_judgments = [
        Judgment(cluster_id=i, label="test", difficulty="easy", quality=4)
        for i in range(10)
    ]
    result = detector.detect_drift("model_a", current_judgments)
    assert result["drifted"] is True
    assert result["severity"] in ("HIGH", "MEDIUM")


def test_drift_detector_hallucination_increase():
    detector = DriftDetector(hallucination_threshold=0.02)

    baseline = [Judgment(cluster_id=i, label="t", difficulty="easy", quality=7) for i in range(10)]
    detector.set_baseline("m", baseline)

    current = [Judgment(cluster_id=i, label="t", difficulty="easy", quality=7, hallucination=(i < 3)) for i in range(10)]
    result = detector.detect_drift("m", current)
    assert result["drifted"] is True


def test_kl_divergence():
    p = {"a": 0.5, "b": 0.5}
    q = {"a": 0.5, "b": 0.5}
    assert KL_divergence(p, q) < 0.001


def test_js_divergence():
    p = {"a": 0.8, "b": 0.2}
    q = {"a": 0.2, "b": 0.8}
    assert JS_divergence(p, q) > 0


def test_cosine_similarity():
    a = [1, 0, 0]
    b = [1, 0, 0]
    assert cosine_similarity(a, b) == 1.0

    c = [0, 1, 0]
    assert cosine_similarity(a, c) == 0.0


def test_psi():
    expected = {"a": 0.5, "b": 0.5}
    actual = {"a": 0.8, "b": 0.2}
    assert PSI(expected, actual) > 0
