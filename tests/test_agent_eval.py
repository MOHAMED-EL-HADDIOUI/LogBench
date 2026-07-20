"""Tests for agent evaluation framework."""

from logbench.agent_eval.trajectory import TrajectoryEvaluator, AgentRun, AgentStep


def test_evaluate_perfect_run():
    evaluator = TrajectoryEvaluator()
    run = AgentRun(
        run_id="r1",
        query="How do I reset my password?",
        steps=[
            AgentStep(1, "search", "search_knowledge_base", "password reset", "Go to Settings", 500, True),
            AgentStep(2, "respond", "", "", "To reset your password...", 200, True),
        ],
        final_answer="To reset your password, go to Settings > Security.",
        total_duration_ms=700,
    )
    result = evaluator.evaluate(run)
    assert result["overall_score"] > 0.6
    assert result["execution"]["success_rate"] == 1.0


def test_evaluate_run_with_errors():
    evaluator = TrajectoryEvaluator()
    run = AgentRun(
        run_id="r2",
        query="Fix my account",
        steps=[
            AgentStep(1, "search", "search", "", "found", 500, True),
            AgentStep(2, "api_call", "api", "", "", 1000, False, "timeout"),
            AgentStep(3, "retry", "api", "", "success", 800, True),
        ],
        final_answer="Fixed",
        total_duration_ms=2300,
    )
    result = evaluator.evaluate(run)
    assert result["error_handling"]["errors"] == 1
    assert result["error_handling"]["recovered"] is True


def test_evaluate_empty_run():
    evaluator = TrajectoryEvaluator()
    run = AgentRun(run_id="r3", query="test")
    result = evaluator.evaluate(run)
    assert result["overall_score"] == 0 or result["total_steps"] == 0
