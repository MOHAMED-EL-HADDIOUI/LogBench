"""Tests for reliability engineering."""

import pytest
from logbench.reliability.circuit_breaker import CircuitBreaker, CircuitOpenError
from logbench.reliability.retry import RetryPolicy
from logbench.reliability.idempotency import IdempotencyGuard


def test_circuit_breaker_closed():
    cb = CircuitBreaker("test", failure_threshold=3)
    result = cb.call(lambda: "ok")
    assert result == "ok"
    assert cb.state.value == "closed"


def test_circuit_breaker_opens():
    cb = CircuitBreaker("test", failure_threshold=3)
    for _ in range(3):
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
    assert cb.state.value == "open"


def test_circuit_breaker_rejects():
    cb = CircuitBreaker("test", failure_threshold=1)
    with pytest.raises(ValueError):
        cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
    with pytest.raises(CircuitOpenError):
        cb.call(lambda: "ok")


def test_retry_policy_success():
    policy = RetryPolicy(max_retries=3, base_delay=0.01)
    result = policy.execute(lambda: "ok")
    assert result == "ok"


def test_retry_policy_eventual_success():
    call_count = 0
    def flaky():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ValueError("fail")
        return "ok"

    policy = RetryPolicy(max_retries=3, base_delay=0.01)
    result = policy.execute(flaky)
    assert result == "ok"
    assert call_count == 3


def test_idempotency_guard():
    guard = IdempotencyGuard(ttl_seconds=60)
    assert guard.check("op1") is True
    assert guard.check("op1") is False
    assert guard.check("op2") is True
