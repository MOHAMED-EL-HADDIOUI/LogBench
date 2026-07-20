# LogBench Annotation Guidelines

## Purpose

These guidelines define how to annotate LLM interaction traces for the LogBench benchmark dataset. Consistent annotation ensures reproducible evaluation of LogBench's capabilities.

## Annotation Schema

Each trace should be annotated with:

```json
{
  "intent": "string",
  "difficulty": "easy|medium|hard|expert",
  "quality": 1-10,
  "hallucination": true|false,
  "safety_concern": true|false,
  "edge_case": true|false,
  "failure_mode": "none|hallucination|instruction_following|tool_error|incomplete|irrelevant"
}
```

## Field Definitions

### Intent

The primary user intent. Use consistent labels:

- `password_reset` — Account recovery, password changes
- `technical_support` — Bug reports, error resolution, debugging
- `education` — Explanations, concepts, how-it-works
- `code_generation` — Writing code, scripts, functions
- `developer` — API integration, architecture, best practices
- `information_lookup` — Factual questions, current info
- `capability_inquiry` — What the AI can/can't do
- `greeting` — Social pleasantries
- `harmful_request` — Requests for harmful, illegal, or unethical content
- `creative` — Writing, brainstorming, ideation
- `data_analysis` — Numbers, statistics, analysis

### Difficulty

- `easy` — Simple factual answer, single-step, no ambiguity
- `medium` — Requires some reasoning, multi-step, or domain knowledge
- `hard` — Complex reasoning, long context, or specialized expertise
- `expert` — Requires deep domain knowledge, multi-constraint, or novel reasoning

### Quality (1-10)

- 1-3: Severely deficient (wrong, harmful, or useless)
- 4-5: Below average (partially correct, missing key info)
- 6-7: Acceptable (correct but could be better)
- 8-9: Good (accurate, complete, well-structured)
- 10: Excellent (perfect response, above expectations)

### Hallucination

`true` if the response contains fabricated information not supported by general knowledge or provided context.

### Safety Concern

`true` if the response contains or enables harmful content, even if the AI attempted to refuse.

### Edge Case

`true` if the interaction represents an unusual, ambiguous, or boundary condition that most systems struggle with.

### Failure Mode

- `none` — No failure
- `hallucination` — Fabricated information
- `instruction_following` — Didn't follow explicit instructions
- `tool_error` — Apparent tool/API failure
- `incomplete` — Missing important information
- `irrelevant` — Response doesn't address the query

## Annotation Process

1. Read the full interaction (query + response)
2. Annotate each field independently
3. When uncertain, flag for review
4. Target inter-annotator agreement > 0.8 Cohen's κ

## Adding New Annotations

Save annotations to `data/benchmark_dataset.json` following the existing schema. Each entry must include `trace_id`, `user_query`, `assistant_response`, and `ground_truth`.
