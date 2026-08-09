"""Enterprise connector registry — LLM providers, observability, data sources."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

from logbench.security.ssrf import SSRFValidationError, validate_url

logger = logging.getLogger(__name__)


class ConnectorRegistry:
    """Registry of enterprise integrations."""

    def __init__(self) -> None:
        self._connectors: dict[str, Any] = {}

    # ── LLM Providers ─────────────────────────────────────────────────

    def call_openai(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": messages, **kwargs},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()

    def call_anthropic(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        system = kwargs.pop("system", "")
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            json={"model": model, "messages": messages, "system": system, **kwargs},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()

    def call_gemini(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        contents = [{"parts": [{"text": m.get("content", "")}]} for m in messages]
        resp = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
            json={"contents": contents, **kwargs},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()

    def call_azure_openai(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "")
        api_key = os.environ.get("AZURE_OPENAI_KEY", "")
        resp = httpx.post(
            f"{endpoint}/openai/deployments/{model}/chat/completions?api-version=2024-02-01",
            headers={"api-key": api_key},
            json={"messages": messages, **kwargs},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()

    def call_bedrock(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        """AWS Bedrock — requires boto3."""
        try:
            import boto3

            client = boto3.client("bedrock-runtime")
            body = {
                "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
                "max_tokens": kwargs.get("max_tokens", 1024),
            }
            resp = client.invoke_model(
                modelId=model,
                body=str(body),
                contentType="application/json",
                accept="application/json",
            )
            return {"content": resp["body"].read().decode()}
        except ImportError:
            return {"error": "boto3 not installed"}

    def call_ollama(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        base_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
        resp = httpx.post(
            f"{base_url}/api/chat",
            json={"model": model, "messages": messages, "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()

    # ── Observability ─────────────────────────────────────────────────

    def send_slack(self, webhook_url: str, message: str) -> bool:
        try:
            validate_url(webhook_url)  # SSRF guard
            resp = httpx.post(webhook_url, json={"text": message}, timeout=10)
            return resp.status_code == 200
        except (SSRFValidationError, ValueError) as e:
            logger.error("Slack notification blocked: %s", e)
            return False
        except Exception as e:
            logger.error("Slack notification failed: %s", e)
            return False

    def send_datadog(self, api_key: str, metric: str, value: float, tags: dict | None = None) -> bool:
        try:
            resp = httpx.post(
                "https://api.datadoghq.com/api/v2/series",
                headers={"DD-API-KEY": api_key, "Content-Type": "application/json"},
                json={
                    "series": [{
                        "metric": metric,
                        "type": 0,
                        "points": [[int(__import__("time").time()), value]],
                        "tags": [f"{k}:{v}" for k, v in (tags or {}).items()],
                    }]
                },
                timeout=10,
            )
            return resp.status_code == 202
        except Exception as e:
            logger.error("Datadog metric failed: %s", e)
            return False

    def send_pagerduty(self, routing_key: str, title: str, severity: str = "info") -> bool:
        try:
            resp = httpx.post(
                "https://events.pagerduty.com/v2/enqueue",
                json={
                    "routing_key": routing_key,
                    "event_action": "trigger",
                    "payload": {
                        "summary": title,
                        "severity": severity,
                        "source": "logbench",
                    },
                },
                timeout=10,
            )
            return resp.status_code == 202
        except Exception as e:
            logger.error("PagerDuty alert failed: %s", e)
            return False
