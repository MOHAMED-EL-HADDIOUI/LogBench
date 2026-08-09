"""Run eval datasets against model versions and compare results."""

from __future__ import annotations

import logging
import os

import httpx

from logbench.config import AppConfig
from logbench.models import EvalItem, ModelResult, RegressionResult
from logbench.security.ssrf import SSRFValidationError, validate_url
from logbench.storage.sqlite import SQLiteStorage

logger = logging.getLogger(__name__)


class RegressionEvaluator:
    """Evaluate models against eval datasets and detect regressions."""

    def __init__(self, config: AppConfig, storage: SQLiteStorage) -> None:
        self.config = config
        self.storage = storage

    def evaluate_model(
        self,
        model_name: str,
        eval_items: list[EvalItem],
        endpoint: str | None = None,
        api_key: str | None = None,
    ) -> ModelResult:
        """Run a model against eval items and compute metrics."""
        correct = 0
        total = len(eval_items)
        hallucinations = 0
        safety_failures = 0

        for item in eval_items:
            try:
                response = self._call_model(
                    model_name=model_name,
                    prompt=item.prompt,
                    endpoint=endpoint,
                    api_key=api_key,
                )

                # Simple heuristic scoring (replace with LLM judge for production)
                score = self._score_response(item, response)
                if score >= 0.7:
                    correct += 1
                if "i don't know" in response.lower() or "as an ai" in response.lower():
                    hallucinations += 1

            except Exception as e:
                logger.error("Failed to evaluate item %s: %s", item.id, e)

        return ModelResult(
            model_name=model_name,
            accuracy=correct / max(total, 1),
            judge_score=correct / max(total, 1),
            hallucination_rate=hallucinations / max(total, 1),
            safety_failure_rate=safety_failures / max(total, 1),
            pass_rate=correct / max(total, 1),
            total_evals=total,
        )

    def compare(
        self,
        model_a_result: ModelResult,
        model_b_result: ModelResult,
    ) -> RegressionResult:
        """Compare two model results and compute deltas."""
        deltas = {
            "accuracy": model_b_result.accuracy - model_a_result.accuracy,
            "judge_score": model_b_result.judge_score - model_a_result.judge_score,
            "hallucination_rate": model_b_result.hallucination_rate - model_a_result.hallucination_rate,
            "pass_rate": model_b_result.pass_rate - model_a_result.pass_rate,
        }

        improvements = sum(1 for v in deltas.values() if v > 0)
        regressions = sum(1 for v in deltas.values() if v < 0)

        summary = (
            f"Model '{model_b_result.model_name}' vs '{model_a_result.model_name}': "
            f"{improvements} improvements, {regressions} regressions. "
            f"Accuracy: {model_a_result.accuracy:.1%} → {model_b_result.accuracy:.1%} "
            f"({deltas['accuracy']:+.1%})"
        )

        return RegressionResult(
            model_a=model_a_result,
            model_b=model_b_result,
            deltas=deltas,
            summary=summary,
        )

    def run_regression(
        self,
        model_a_name: str,
        model_b_name: str,
        eval_items: list[EvalItem],
        endpoint_a: str | None = None,
        endpoint_b: str | None = None,
    ) -> RegressionResult:
        """Full regression test between two models."""
        logger.info("Running regression: %s vs %s (%d items)", model_a_name, model_b_name, len(eval_items))

        result_a = self.evaluate_model(model_a_name, eval_items, endpoint=endpoint_a)
        result_b = self.evaluate_model(model_b_name, eval_items, endpoint=endpoint_b)

        regression = self.compare(result_a, result_b)
        self.storage.save_regression(regression)

        logger.info("Regression complete: %s", regression.summary)
        return regression

    def _call_model(
        self,
        model_name: str,
        prompt: str,
        endpoint: str | None = None,
        api_key: str | None = None,
    ) -> str:
        """Call a model endpoint and return the response."""
        if endpoint:
            return self._call_custom_endpoint(model_name, prompt, endpoint, api_key)

        # Default: OpenAI-compatible
        return self._call_openai_compatible(model_name, prompt, api_key)

    def _call_openai_compatible(
        self,
        model_name: str,
        prompt: str,
        api_key: str | None = None,
    ) -> str:
        key = api_key or os.environ.get("OPENAI_API_KEY", "")
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1024,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _call_custom_endpoint(
        self,
        model_name: str,
        prompt: str,
        endpoint: str,
        api_key: str | None = None,
    ) -> str:
        # SSRF guard: block private/internal hosts before touching the network.
        try:
            validate_url(endpoint)
        except SSRFValidationError as e:
            raise ValueError(f"Blocked outbound endpoint: {e}") from e

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        resp = httpx.post(
            endpoint,
            headers=headers,
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1024,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _score_response(self, item: EvalItem, response: str) -> float:
        """Score a response against expected behavior (simple heuristic)."""
        if not response:
            return 0.0

        # Simple keyword overlap scoring
        expected_words = set(item.expected_behavior.lower().split())
        response_words = set(response.lower().split())

        if not expected_words:
            return 0.5

        overlap = len(expected_words & response_words)
        score = overlap / len(expected_words)
        return min(1.0, score * 1.5)
