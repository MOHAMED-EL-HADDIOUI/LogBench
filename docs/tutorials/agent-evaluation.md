# Agent Evaluation Tutorial

Evaluate AI agent execution quality — tool selection, planning, error handling.

## What Gets Evaluated

| Dimension | Weight | What it Measures |
|-----------|--------|-----------------|
| Tool Selection | 25% | Appropriate tools, no redundancy |
| Planning Quality | 25% | Logical flow, reasoning, conclusion |
| Execution Success | 25% | Steps completed successfully |
| Efficiency | 15% | Fewer steps, faster execution |
| Error Handling | 10% | Recovery from failures |

## Example: Evaluate an Agent Run

```python
from logbench.agent_eval import TrajectoryEvaluator
from logbench.agent_eval.trajectory import AgentRun, AgentStep

# Define the agent execution trace
run = AgentRun(
    run_id="run_001",
    query="What's the weather in Tokyo and how do I reset my password?",
    steps=[
        AgentStep(1, "reason", "", "", "", 100, True),
        AgentStep(2, "search", "weather_api", "Tokyo weather", "Sunny, 25°C", 500, True),
        AgentStep(3, "search", "knowledge_base", "password reset", "Go to Settings > Security", 300, True),
        AgentStep(4, "respond", "", "", "Weather: Sunny 25°C. Password: Settings > Security", 200, True),
    ],
    final_answer="Tokyo is sunny at 25°C. To reset your password, go to Settings > Security.",
    total_duration_ms=1100,
)

# Evaluate
evaluator = TrajectoryEvaluator()
result = evaluator.evaluate(run)

print(f"Overall Score: {result['overall_score']:.2%}")
print(f"Grade: {result['quality_grade']}")
print(f"Tools Used: {result['tools_used']}")
print(f"Steps: {result['total_steps']}")
print(f"Duration: {result['total_duration_ms']}ms")

# Detailed breakdown
print(f"\nTool Selection: {result['tool_selection']['score']:.2%}")
print(f"Planning: {result['planning']['score']:.2%}")
print(f"Execution: {result['execution']['score']:.2%}")
print(f"Efficiency: {result['efficiency']['score']:.2%}")
print(f"Error Handling: {result['error_handling']['score']:.2%}")
```

## Example: Evaluate with Errors

```python
# Agent that encountered and recovered from an error
run_with_errors = AgentRun(
    run_id="run_002",
    query="Book a flight to Paris",
    steps=[
        AgentStep(1, "search", "flight_api", "Paris flights", "Found 3 options", 800, True),
        AgentStep(2, "api_call", "booking_api", "book flight", "", 2000, False, "API timeout"),
        AgentStep(3, "retry", "booking_api", "book flight", "Booked successfully", 1500, True),
    ],
    final_answer="Flight booked successfully.",
    total_duration_ms=4300,
)

result = evaluator.evaluate(run_with_errors)
print(f"Errors: {result['error_handling']['errors']}")
print(f"Recovered: {result['error_handling']['recovered']}")
```

## Scoring Guide

| Grade | Score | Meaning |
|-------|-------|---------|
| A | > 85% | Excellent agent behavior |
| B | 70-85% | Good, minor improvements possible |
| C | 50-70% | Acceptable, needs optimization |
| D | 30-50% | Poor, significant issues |
| F | < 30% | Failing, requires redesign |
