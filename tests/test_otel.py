"""Tests for OpenTelemetry observability."""

from logbench.otel.tracing import trace_span, trace_function
from logbench.otel.metrics import counter, histogram, measure_latency


def test_trace_span():
    with trace_span("test_span", {"key": "value"}):
        pass  # Should not raise


def test_trace_function():
    @trace_function("test_fn")
    def my_func(x):
        return x + 1

    result = my_func(5)
    assert result == 6


def test_counter():
    c = counter("test_counter", "A test counter")
    c.add(1, {"env": "test"})
    assert c is not None


def test_histogram():
    h = histogram("test_histogram", "A test histogram")
    h.record(0.5, {"env": "test"})
    assert h is not None


def test_measure_latency():
    with measure_latency("test_op"):
        pass  # Should record latency
