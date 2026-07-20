"""OpenTelemetry distributed tracing setup."""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)

_tracer = None
_enabled = False


def init_tracing(
    service_name: str = "logbench",
    exporter_type: str = "console",
    endpoint: str | None = None,
    sample_rate: float = 1.0,
) -> None:
    """Initialize OpenTelemetry tracing."""
    global _tracer, _enabled

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

        resource = Resource.create({"service.name": service_name})
        sampler = TraceIdRatioBased(sample_rate)
        provider = TracerProvider(resource=resource, sampler=sampler)

        if exporter_type == "otlp" and endpoint:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            exporter = OTLPSpanExporter(endpoint=endpoint)
        elif exporter_type == "jaeger" and endpoint:
            from opentelemetry.exporter.jaeger.thrift import JaegerExporter
            exporter = JaegerExporter(agent_host_name=endpoint.split(":")[0], agent_port=int(endpoint.split(":")[1]))
        else:
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter
            exporter = ConsoleSpanExporter()

        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        _tracer = trace.get_tracer(service_name)
        _enabled = True
        logger.info("OpenTelemetry tracing initialized: %s (exporter=%s)", service_name, exporter_type)
    except ImportError:
        logger.warning("opentelemetry not installed — tracing disabled")
        _enabled = False


def get_tracer() -> Any:
    """Get the global tracer."""
    return _tracer


def is_enabled() -> bool:
    return _enabled


@contextmanager
def trace_span(name: str, attributes: dict[str, Any] | None = None) -> Generator[None, None, None]:
    """Context manager for creating a traced span."""
    if not _enabled or _tracer is None:
        yield
        return

    with _tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        try:
            yield
        except Exception as e:
            span.record_exception(e)
            from opentelemetry import trace as otel_trace
            span.set_status(otel_trace.Status(otel_trace.StatusCode.ERROR, str(e)))
            raise


def trace_function(name: str | None = None):
    """Decorator to trace a function call."""
    def decorator(fn):
        span_name = name or f"{fn.__module__}.{fn.__qualname__}"

        def wrapper(*args, **kwargs):
            with trace_span(span_name, {"function": fn.__qualname__}):
                return fn(*args, **kwargs)
        return wrapper
    return decorator
