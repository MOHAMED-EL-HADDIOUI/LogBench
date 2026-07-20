"""OpenTelemetry-first observability — traces, metrics, logs."""

from logbench.otel.logging import init_logging
from logbench.otel.metrics import get_metrics, init_metrics
from logbench.otel.tracing import get_tracer, init_tracing

__all__ = ["init_tracing", "get_tracer", "init_metrics", "get_metrics", "init_logging"]
