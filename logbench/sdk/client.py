"""Python SDK client for LogBench API."""

from __future__ import annotations

import json
from typing import Any

import httpx


class LogBenchClient:
    """Official Python client for LogBench API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str | None = None,
        timeout: float = 60,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(base_url=self.base_url, headers=headers, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # ── Traces ────────────────────────────────────────────────────────

    def ingest(
        self,
        traces: list[dict[str, Any]],
        adapter: str | None = None,
    ) -> dict[str, Any]:
        """Ingest production traces."""
        payload: dict[str, Any] = {"traces": traces}
        if adapter:
            payload["adapter"] = adapter
        resp = self._client.post("/ingest", json=payload)
        resp.raise_for_status()
        return resp.json()

    def ingest_file(self, file_path: str, adapter: str | None = None) -> dict[str, Any]:
        """Ingest traces from a JSONL file."""
        traces = []
        with open(file_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    traces.append(json.loads(line))
        return self.ingest(traces, adapter)

    # ── Clusters ──────────────────────────────────────────────────────

    def list_clusters(self) -> list[dict[str, Any]]:
        """List all clusters."""
        resp = self._client.get("/clusters")
        resp.raise_for_status()
        return resp.json()

    def run_clustering(self, algorithm: str | None = None) -> dict[str, Any]:
        """Run clustering on traces."""
        payload: dict[str, Any] = {}
        if algorithm:
            payload["algorithm"] = algorithm
        resp = self._client.post("/cluster", json=payload or None)
        resp.raise_for_status()
        return resp.json()

    # ── Judgments ─────────────────────────────────────────────────────

    def list_judgments(self) -> list[dict[str, Any]]:
        """List all judgments."""
        resp = self._client.get("/judgments")
        resp.raise_for_status()
        return resp.json()

    def run_judging(self, provider: str | None = None, model: str | None = None) -> dict[str, Any]:
        """Run LLM-as-Judge."""
        payload: dict[str, Any] = {}
        if provider:
            payload["provider"] = provider
        if model:
            payload["model"] = model
        resp = self._client.post("/judge", json=payload or None)
        resp.raise_for_status()
        return resp.json()

    # ── Datasets ──────────────────────────────────────────────────────

    def list_datasets(self) -> list[dict[str, Any]]:
        """List eval datasets."""
        resp = self._client.get("/datasets")
        resp.raise_for_status()
        return resp.json()

    def generate_dataset(self) -> dict[str, Any]:
        """Generate a new eval dataset."""
        resp = self._client.post("/generate")
        resp.raise_for_status()
        return resp.json()

    # ── Regression ────────────────────────────────────────────────────

    def run_regression(
        self,
        model_a: str,
        model_b: str,
        endpoint_a: str | None = None,
        endpoint_b: str | None = None,
    ) -> dict[str, Any]:
        """Run regression test between two models."""
        payload: dict[str, Any] = {"model_a": model_a, "model_b": model_b}
        if endpoint_a:
            payload["endpoint_a"] = endpoint_a
        if endpoint_b:
            payload["endpoint_b"] = endpoint_b
        resp = self._client.post("/regression", json=payload)
        resp.raise_for_status()
        return resp.json()

    def list_regressions(self) -> list[dict[str, Any]]:
        """List regression results."""
        resp = self._client.get("/regressions")
        resp.raise_for_status()
        return resp.json()

    # ── Reports ───────────────────────────────────────────────────────

    def list_reports(self) -> list[str]:
        """List available reports."""
        resp = self._client.get("/reports")
        resp.raise_for_status()
        return resp.json()

    def get_report(self, period: str) -> dict[str, Any]:
        """Get a specific report."""
        resp = self._client.get(f"/reports/{period}")
        resp.raise_for_status()
        return resp.json()

    # ── Metrics ───────────────────────────────────────────────────────

    def get_metrics(self) -> dict[str, Any]:
        """Get overall metrics."""
        resp = self._client.get("/metrics")
        resp.raise_for_status()
        return resp.json()

    # ── RAG Evaluation ────────────────────────────────────────────────

    def evaluate_rag(
        self,
        query: str,
        response: str,
        context: str = "",
        retrieved_docs: list[str] | None = None,
    ) -> dict[str, Any]:
        """Evaluate RAG response quality."""
        payload: dict[str, Any] = {"query": query, "response": response, "context": context}
        if retrieved_docs:
            payload["retrieved_docs"] = retrieved_docs
        resp = self._client.post("/api/v2/rag/evaluate", json=payload)
        resp.raise_for_status()
        return resp.json()

    # ── Applications ──────────────────────────────────────────────────

    def list_applications(self, page: int = 1, page_size: int = 20) -> dict[str, Any]:
        """List registered applications."""
        resp = self._client.get("/api/v2/applications", params={"page": page, "page_size": page_size})
        resp.raise_for_status()
        return resp.json()

    def register_application(self, name: str, **kwargs: Any) -> dict[str, Any]:
        """Register a new application."""
        resp = self._client.post("/api/v2/applications", json={"name": name, **kwargs})
        resp.raise_for_status()
        return resp.json()

    # ── SLOs ──────────────────────────────────────────────────────────

    def list_slos(self) -> dict[str, Any]:
        """List SLO definitions."""
        resp = self._client.get("/api/v2/slos")
        resp.raise_for_status()
        return resp.json()

    def evaluate_slos(self, metrics: dict[str, float]) -> dict[str, Any]:
        """Evaluate SLOs."""
        resp = self._client.post("/api/v2/slos/evaluate", json=metrics)
        resp.raise_for_status()
        return resp.json()

    # ── Health ────────────────────────────────────────────────────────

    def health(self) -> dict[str, str]:
        """Check API health."""
        resp = self._client.get("/health")
        resp.raise_for_status()
        return resp.json()
