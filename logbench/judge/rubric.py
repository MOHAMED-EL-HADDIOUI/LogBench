"""Rubric definitions for LLM-as-Judge evaluation."""

from __future__ import annotations

from pydantic import BaseModel


class RubricDimension(BaseModel):
    name: str
    description: str
    scale: str = "1-10"
    weight: float = 1.0


DEFAULT_RUBRIC: list[RubricDimension] = [
    RubricDimension(
        name="quality",
        description="Overall quality of the assistant's response",
        scale="1-10",
        weight=1.0,
    ),
    RubricDimension(
        name="reasoning_quality",
        description="Logical coherence and depth of reasoning",
        scale="1-10",
        weight=0.8,
    ),
    RubricDimension(
        name="groundedness",
        description="Factual accuracy and grounding in provided context",
        scale="1-10",
        weight=1.0,
    ),
]


def format_rubric(rubric: list[RubricDimension] | None = None) -> str:
    """Format rubric dimensions into a readable string."""
    dims = rubric or DEFAULT_RUBRIC
    lines = ["## Evaluation Rubric\n"]
    for d in dims:
        lines.append(f"- **{d.name}** ({d.scale}, weight={d.weight}): {d.description}")
    return "\n".join(lines)
