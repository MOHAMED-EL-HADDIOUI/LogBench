"""OpenTelemetry metrics setup — counters, histograms, gauges."""

from __future__ import annotations

import logging
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)

_meter = None
_counters: dict[str, Any] = {}
_histograms: dict[str, Any] = {}
_gauges: dict[str, Any] = {}
_enabled = False


def init_metrics(
    service_name: str = "logbench",
    exporter_type: str = "console",
    endpoint: str | None = None,
) -> None:
    """Initialize OpenTelemetry metrics."""
    global _meter, _enabled

    try:
        from opentelemetry import metrics
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.resources import Resource

        resource = Resource.create({"service.name": service_name})
        provider = MeterProvider(resource=resource)

        if exporter_type == "prometheus":
            from opentelemetry.exporter.prometheus import PrometheusMetricReader
            reader = PrometheusMetricReader()
            provider = MeterProvider(resource=resource, metric_readers=[reader])
        elif exporter_type == "otlp" and endpoint:
            from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
            OTLPMetricExporter(endpoint=endpoint)

        metrics.set_meter_provider(provider)
        _meter = metrics.get_meter(service_name)
        _enabled = True
        logger.info("OpenTelemetry metrics initialized: %s", service_name)
    except ImportError:
        logger.warning("opentelemetry not installed — metrics disabled")
        _enabled = False


def get_metrics() -> Any:
    return _meter


def counter(name: str, description: str = "") -> Any:
    """Get or create a counter."""
    if name in _counters:
        return _counters[name]
    if _meter:
        c = _meter.create_counter(name, description=description)
        _counters[name] = c
        return c
    return _DummyCounter()


def histogram(name: str, description: str = "") -> Any:
    """Get or create a histogram."""
    if name in _histograms:
        return _histograms[name]
    if _meter:
        h = _meter.create_histogram(name, description=description)
        _histograms[name] = h
        return h
    return _DummyHistogram()


def gauge(name: str, description: str = "") -> Any:
    """Get or create an observable gauge."""
    if name in _gauges:
        return _gauges[name]
    if _meter:
        from opentelemetry import metrics as otel_metrics

        def callback(options):
            yield otel_metrics.Observation(_gauges.get(name, 0), {})

        g = _meter.create_observable_gauge(name, callbacks=[callback], description=description)
        _gauges[name] = 0
        return g
    return _DummyGauge()


def set_gauge(name: str, value: float) -> None:
    """Set a gauge value."""
    _gauges[name] = value


@contextmanager
def measure_latency(name: str, attributes: dict[str, Any] | None = None) -> Generator[None, None, None]:
    """Measure execution time as a histogram."""
    start = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start
        h = histogram(f"{name}_duration_seconds")
        if hasattr(h, "record"):
            h.record(elapsed, attributes or {})


class _DummyCounter:
    def add(self, *args, **kwargs): pass

class _DummyHistogram:
    def record(self, *args, **kwargs): pass

class _DummyGauge:
    pass
