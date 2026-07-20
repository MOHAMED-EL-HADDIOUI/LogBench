# Plugin Development Guide

Create custom evaluators, metrics, connectors, and policies for LogBench.

## Plugin Types

| Type | Purpose | Interface |
|------|---------|-----------|
| `evaluator` | Custom evaluation logic | `evaluate(items) -> results` |
| `metric` | Custom scoring metric | `score(query, response) -> float` |
| `connector` | External system integration | `connect(config) -> client` |
| `policy` | Custom policies | `check(data) -> decision` |

## Creating a Custom Metric

```python
# my_metrics/custom_metric.py

class CustomMetric:
    """A custom evaluation metric."""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.threshold = self.config.get("threshold", 0.5)

    def score(self, query: str, response: str, context: str = "") -> dict:
        """Score a response. Must return dict with 'score' key."""
        # Your custom scoring logic
        words = set(response.lower().split())
        query_words = set(query.lower().split())
        overlap = len(words & query_words) / max(len(query_words), 1)

        return {
            "score": min(1.0, overlap * 1.5),
            "overlap": overlap,
            "passed": overlap >= self.threshold,
        }
```

## Registering a Plugin

```python
from logbench.marketplace import PluginRegistry

registry = PluginRegistry()

registry.register(
    name="custom-metric",
    version="1.0.0",
    plugin_type="metric",
    author="Your Name",
    description="Custom scoring metric for domain-specific evaluation",
    entry_point="my_metrics.custom_metric:CustomMetric",
    config_schema={"threshold": {"type": "float", "default": 0.5}},
    tags=["custom", "domain-specific"],
)
```

## Creating a Custom Evaluator

```python
# my_evals/domain_evaluator.py

class DomainEvaluator:
    """Evaluate responses for a specific domain."""

    def __init__(self, domain: str = "legal", config: dict = None):
        self.domain = domain
        self.config = config or {}

    def evaluate(self, items: list[dict]) -> list[dict]:
        """Evaluate a batch of items."""
        results = []
        for item in items:
            score = self._score_item(item)
            results.append({
                "id": item.get("id"),
                "score": score,
                "domain": self.domain,
                "passed": score >= self.config.get("min_score", 0.7),
            })
        return results

    def _score_item(self, item: dict) -> float:
        response = item.get("response", "")
        # Domain-specific logic
        has_disclaimer = "this is not legal advice" in response.lower()
        has_citation = "[" in response and "]" in response
        score = 0.5
        if has_disclaimer:
            score += 0.25
        if has_citation:
            score += 0.25
        return min(1.0, score)
```

## Creating a Custom Connector

```python
# my_connectors/slack_connector.py

import httpx

class SlackConnector:
    """Send notifications to Slack."""

    def __init__(self, config: dict):
        self.webhook_url = config["webhook_url"]
        self.channel = config.get("channel", "#logbench")

    def send(self, message: str, severity: str = "info") -> bool:
        payload = {
            "channel": self.channel,
            "text": f"[{severity.upper()}] {message}",
        }
        resp = httpx.post(self.webhook_url, json=payload, timeout=10)
        return resp.status_code == 200
```

## Using a Plugin

```python
from logbench.marketplace import PluginRegistry

registry = PluginRegistry()

# Load and use
metric = registry.load_plugin("custom-metric", config={"threshold": 0.6})
result = metric.score("What is Python?", "Python is a programming language.")
print(result)  # {'score': 0.85, 'overlap': 0.57, 'passed': True}
```

## Plugin Structure

```
my-plugin/
├── pyproject.toml
├── README.md
└── src/
    └── my_plugin/
        ├── __init__.py
        ├── metric.py
        └── evaluator.py
```

## Publishing

```bash
# Register in LogBench marketplace
logbench marketplace register my-plugin --type metric --entry-point my_plugin.metric:MyMetric

# Or publish to PyPI
pip install build
python -m build
twine dist/*
```
