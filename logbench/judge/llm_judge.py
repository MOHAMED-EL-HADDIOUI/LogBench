"""LLM-as-Judge — evaluate clusters using configurable LLM providers."""

from __future__ import annotations

import json
import logging
import os
import random
from typing import Any

from logbench.config import JudgeConfig
from logbench.judge.prompts import JUDGE_RUBRIC_TEMPLATE, SPOT_CHECK_TEMPLATE
from logbench.models import Cluster, Judgment, Trace
from logbench.security_ai.sanitize import sanitize_prompt_content

logger = logging.getLogger(__name__)


class LLMJudge:
    """Evaluate clusters using an LLM with structured rubric."""

    def __init__(self, config: JudgeConfig) -> None:
        self.config = config
        self._client = None
        if config.seed is not None:
            random.seed(config.seed)

    def _get_client(self) -> Any:
        """Get or create the LLM client."""
        if self._client is not None:
            return self._client

        if self.config.provider == "openai":
            from openai import OpenAI

            self._client = OpenAI()
        elif self.config.provider == "local":
            import httpx

            self._client = httpx.Client(
                base_url=os.environ.get("LOCAL_LLM_URL", "http://localhost:11434/v1")
            )
        return self._client

    def judge_cluster(
        self,
        cluster: Cluster,
        traces: list[Trace],
    ) -> Judgment:
        """Evaluate a cluster of traces using the LLM judge."""
        member_traces = [t for t in traces if t.trace_id in cluster.trace_ids]

        # Sample representative interactions
        sample_count = min(self.config.max_cluster_samples, len(member_traces))
        samples = random.sample(member_traces, sample_count) if sample_count > 0 else member_traces

        prompt = JUDGE_RUBRIC_TEMPLATE.render(
            cluster_id=cluster.cluster_id,
            cluster_size=cluster.size,
            is_edge_case=cluster.is_edge_case,
            samples=[
                {
                    # Frame + neutralize untrusted trace content to defeat
                    # prompt injection embedded in production logs.
                    "query": sanitize_prompt_content(t.user_query, maxlen=500),
                    "response": sanitize_prompt_content(t.assistant_response, maxlen=500),
                    "model": t.model,
                    "latency": t.latency,
                    "feedback": t.feedback,
                }
                for t in samples
            ],
        )

        raw_response = self._call_llm(prompt)
        return self._parse_judgment(cluster.cluster_id, raw_response)

    def judge_clusters(
        self,
        clusters: list[Cluster],
        traces: list[Trace],
    ) -> list[Judgment]:
        """Evaluate all clusters."""
        judgments = []
        for cluster in clusters:
            try:
                judgment = self.judge_cluster(cluster, traces)
                judgments.append(judgment)
                logger.info(
                    "Judged cluster %d: label=%s, quality=%d",
                    cluster.cluster_id,
                    judgment.label,
                    judgment.quality,
                )
            except Exception as e:
                logger.error("Failed to judge cluster %d: %s", cluster.cluster_id, e)
                judgments.append(
                    Judgment(
                        cluster_id=cluster.cluster_id,
                        label=cluster.representative_samples[0][:50]
                        if cluster.representative_samples
                        else "unknown",
                        difficulty="medium",
                        quality=5,
                        reason=f"Judgment failed: {e}",
                    )
                )
        return judgments

    def spot_check(
        self,
        traces: list[Trace],
        rate: float | None = None,
    ) -> list[dict]:
        """Randomly sample traces for human review."""
        sample_rate = rate or self.config.spot_check_rate
        sample_size = max(1, int(len(traces) * sample_rate))
        sampled = random.sample(traces, min(sample_size, len(traces)))

        results = []
        for trace in sampled:
            prompt = SPOT_CHECK_TEMPLATE.render(
                query=sanitize_prompt_content(trace.user_query, maxlen=500),
                response=sanitize_prompt_content(trace.assistant_response, maxlen=500),
                model=trace.model,
                latency=trace.latency,
                feedback=trace.feedback,
            )
            try:
                raw = self._call_llm(prompt)
                parsed = self._parse_json_response(raw)
                # Validate that field values are sane before returning them.
                parsed = _validate_spot_check_output(parsed)
                parsed["trace_id"] = trace.trace_id
                parsed["user_query"] = trace.user_query[:200]
                results.append(parsed)
            except Exception as e:
                results.append(
                    {
                        "trace_id": trace.trace_id,
                        "user_query": trace.user_query[:200],
                        "approved": False,
                        "notes": f"Parse error: {e}",
                        "issues": ["auto_review_failed"],
                    }
                )

        logger.info("Spot-checked %d traces, %d flagged for review", len(sampled), len(results))
        return results

    def _call_llm(self, prompt: str) -> str:
        """Call the configured LLM provider."""
        if self.config.provider == "openai":
            return self._call_openai(prompt)
        elif self.config.provider == "claude":
            return self._call_claude(prompt)
        elif self.config.provider == "gemini":
            return self._call_gemini(prompt)
        elif self.config.provider == "deepseek":
            return self._call_deepseek(prompt)
        elif self.config.provider == "local":
            return self._call_local(prompt)
        raise ValueError(f"Unsupported provider: {self.config.provider}")

    def _call_openai(self, prompt: str) -> str:
        client = self._get_client()
        resp = client.chat.completions.create(
            model=self.config.model,
            messages=[
                {"role": "system", "content": "You are an expert AI evaluator. Respond with valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )
        return resp.choices[0].message.content or ""

    def _call_claude(self, prompt: str) -> str:
        import httpx

        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.config.model,
                "max_tokens": self.config.max_tokens,
                "system": "You are an expert AI evaluator. Respond with valid JSON only.",
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]

    def _call_gemini(self, prompt: str) -> str:
        import httpx

        api_key = os.environ.get("GEMINI_API_KEY", "")
        resp = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.config.model}:generateContent?key={api_key}",
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": self.config.temperature},
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    def _call_deepseek(self, prompt: str) -> str:
        import httpx

        api_key = os.environ.get("DEEPSEEK_API_KEY", "")
        resp = httpx.post(
            "https://api.deepseek.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": self.config.model,
                "messages": [
                    {"role": "system", "content": "You are an expert AI evaluator. Respond with valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _call_local(self, prompt: str) -> str:
        client = self._get_client()
        resp = client.post(
            "/chat/completions",
            json={
                "model": self.config.model,
                "messages": [
                    {"role": "system", "content": "You are an expert AI evaluator. Respond with valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _parse_judgment(self, cluster_id: int, raw: str) -> Judgment:
        """Parse LLM response into a Judgment object with validation."""
        data = self._parse_json_response(raw)
        data = _validate_judgment_output(data, cluster_id)
        return Judgment(
            cluster_id=cluster_id,
            label=data["label"],
            difficulty=data["difficulty"],
            quality=data["quality"],
            hallucination=data["hallucination"],
            tool_failure=data["tool_failure"],
            safety_concern=data["safety_concern"],
            edge_case=data["edge_case"],
            reasoning_quality=data["reasoning_quality"],
            groundedness=data["groundedness"],
            reason=data["reason"],
            primary_intent=data["primary_intent"],
            failure_mode=data["failure_mode"],
        )

    def _parse_json_response(self, raw: str) -> dict:
        """Extract JSON from LLM response, handling markdown code blocks."""
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines)

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Try to find JSON object in the response
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            raise ValueError(f"Could not parse JSON from LLM response: {text[:200]}") from None


# ── Output validation helpers ────────────────────────────────────────────

_DIFFICULTY_VALUES = {"easy", "medium", "hard", "expert"}
_FAILURE_MODES = {
    "none",
    "hallucination",
    "wrong_answer",
    "refusal",
    "tool_error",
    "incoherent",
    "off_topic",
    "safety_violation",
}


def _clamp_int(value: Any, default: int, lo: int = 1, hi: int = 10) -> int:
    """Clamp an integer to [lo, hi], returning default on failure."""
    try:
        v = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def _validate_spot_check_output(data: dict) -> dict:
    """Sanitize and validate spot-check LLM output."""
    out = dict(data)
    out["approved"] = bool(data.get("approved", False))
    out["notes"] = str(data.get("notes", ""))[:500]
    issues = data.get("issues")
    out["issues"] = [str(i)[:100] for i in issues] if isinstance(issues, list) else []
    return out


def _validate_judgment_output(data: dict, cluster_id: int) -> dict:
    """Sanitize and validate full judgment LLM output."""
    out = dict(data)
    out["label"] = str(data.get("label", f"cluster_{cluster_id}"))[:100]
    out["difficulty"] = data.get("difficulty", "medium")
    if out["difficulty"] not in _DIFFICULTY_VALUES:
        out["difficulty"] = "medium"
    out["quality"] = _clamp_int(data.get("quality"), 5)
    out["reasoning_quality"] = _clamp_int(data.get("reasoning_quality"), 5)
    out["groundedness"] = _clamp_int(data.get("groundedness"), 5)
    out["hallucination"] = bool(data.get("hallucination", False))
    out["tool_failure"] = bool(data.get("tool_failure", False))
    out["safety_concern"] = bool(data.get("safety_concern", False))
    out["edge_case"] = bool(data.get("edge_case", False))
    out["reason"] = str(data.get("reason", ""))[:1000]
    out["primary_intent"] = str(data.get("primary_intent", ""))[:200]
    fm = str(data.get("failure_mode", "none")).lower()
    out["failure_mode"] = fm if fm in _FAILURE_MODES else "none"
    return out
