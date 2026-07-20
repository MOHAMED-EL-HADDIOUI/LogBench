"""Agent Evaluation Example — evaluate agent execution quality."""

from logbench.agent_eval.trajectory import TrajectoryEvaluator, AgentRun, AgentStep


def main():
    evaluator = TrajectoryEvaluator()

    # Example 1: Good agent run
    good_run = AgentRun(
        run_id="good_001",
        query="What's the weather in Tokyo and how do I reset my password?",
        steps=[
            AgentStep(1, "reason", "", "Analyze multi-part query", "", 50, True),
            AgentStep(2, "search", "weather_api", "Tokyo weather", "Sunny, 25°C", 400, True),
            AgentStep(3, "search", "knowledge_base", "password reset", "Go to Settings > Security", 250, True),
            AgentStep(4, "respond", "", "", "Weather: Sunny 25°C. Password: Settings > Security", 100, True),
        ],
        final_answer="Tokyo is sunny at 25°C. To reset your password, go to Settings > Security.",
        total_duration_ms=800,
    )

    result = evaluator.evaluate(good_run)
    print("Example 1: Good Agent Run")
    print(f"  Score: {result['overall_score']:.0%} ({result['quality_grade']})")
    print(f"  Steps: {result['total_steps']}, Tools: {result['tools_used']}")
    print(f"  Planning: {result['planning']['score']:.0%}")
    print(f"  Execution: {result['execution']['score']:.0%}")

    # Example 2: Agent with error recovery
    recovery_run = AgentRun(
        run_id="recovery_001",
        query="Book a flight to Paris for next Tuesday",
        steps=[
            AgentStep(1, "search", "flight_api", "Paris flights", "Found 3 options", 600, True),
            AgentStep(2, "api_call", "booking_api", "book cheapest", "", 1500, False, "API timeout"),
            AgentStep(3, "retry", "booking_api", "book cheapest", "Booked: $450", 1200, True),
            AgentStep(4, "confirm", "", "", "Flight confirmed", 200, True),
        ],
        final_answer="Flight to Paris booked for $450.",
        total_duration_ms=3500,
    )

    result2 = evaluator.evaluate(recovery_run)
    print("\nExample 2: Agent with Error Recovery")
    print(f"  Score: {result2['overall_score']:.0%} ({result2['quality_grade']})")
    print(f"  Errors: {result2['error_handling']['errors']}")
    print(f"  Recovered: {result2['error_handling']['recovered']}")

    # Example 3: Poor agent run
    poor_run = AgentRun(
        run_id="poor_001",
        query="Explain quantum computing",
        steps=[
            AgentStep(1, "search", "google", "quantum computing", "Many results", 2000, True),
            AgentStep(2, "search", "google", "quantum computing explained", "More results", 2000, True),
            AgentStep(3, "search", "google", "what is quantum", "Even more", 2000, True),
        ],
        final_answer="Quantum computing is a thing.",
        total_duration_ms=6000,
    )

    result3 = evaluator.evaluate(poor_run)
    print("\nExample 3: Poor Agent Run")
    print(f"  Score: {result3['overall_score']:.0%} ({result3['quality_grade']})")
    print(f"  Efficiency: {result3['efficiency']['score']:.0%}")
    print(f"  Planning: {result3['planning']['score']:.0%}")


if __name__ == "__main__":
    main()
