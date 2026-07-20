"""Agent trajectory evaluation — assess tool usage, planning, and execution."""

from __future__ import annotations

from typing import Any


class AgentStep:
    """A single step in an agent execution trace."""

    def __init__(
        self,
        step_id: int,
        action: str,
        tool: str = "",
        input_data: str = "",
        output_data: str = "",
        duration_ms: float = 0,
        success: bool = True,
        error: str = "",
    ) -> None:
        self.step_id = step_id
        self.action = action
        self.tool = tool
        self.input_data = input_data
        self.output_data = output_data
        self.duration_ms = duration_ms
        self.success = success
        self.error = error

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id, "action": self.action, "tool": self.tool,
            "input_data": self.input_data[:200], "output_data": self.output_data[:200],
            "duration_ms": self.duration_ms, "success": self.success, "error": self.error,
        }


class AgentRun:
    """A complete agent execution run."""

    def __init__(
        self,
        run_id: str,
        query: str,
        steps: list[AgentStep] | None = None,
        final_answer: str = "",
        total_duration_ms: float = 0,
    ) -> None:
        self.run_id = run_id
        self.query = query
        self.steps = steps or []
        self.final_answer = final_answer
        self.total_duration_ms = total_duration_ms

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id, "query": self.query,
            "steps": [s.to_dict() for s in self.steps],
            "final_answer": self.final_answer[:500],
            "total_duration_ms": self.total_duration_ms,
        }


class TrajectoryEvaluator:
    """Evaluate agent execution trajectories."""

    def evaluate(self, run: AgentRun) -> dict[str, Any]:
        """Comprehensive evaluation of an agent run."""
        # Tool selection quality
        tool_eval = self._evaluate_tool_selection(run)

        # Planning quality
        planning_eval = self._evaluate_planning(run)

        # Execution success
        execution_eval = self._evaluate_execution(run)

        # Efficiency
        efficiency_eval = self._evaluate_efficiency(run)

        # Error handling
        error_eval = self._evaluate_error_handling(run)

        # Overall score
        overall = (
            0.25 * tool_eval["score"]
            + 0.25 * planning_eval["score"]
            + 0.25 * execution_eval["score"]
            + 0.15 * efficiency_eval["score"]
            + 0.10 * error_eval["score"]
        )

        return {
            "overall_score": round(overall, 4),
            "tool_selection": tool_eval,
            "planning": planning_eval,
            "execution": execution_eval,
            "efficiency": efficiency_eval,
            "error_handling": error_eval,
            "total_steps": len(run.steps),
            "tools_used": list({s.tool for s in run.steps if s.tool}),
            "total_duration_ms": run.total_duration_ms,
            "quality_grade": self._grade(overall),
        }

    def _evaluate_tool_selection(self, run: AgentRun) -> dict[str, Any]:
        """Evaluate if the agent selected appropriate tools."""
        tools_used = [s.tool for s in run.steps if s.tool]
        if not tools_used:
            return {"score": 0.5, "tools_used": 0, "redundant": 0, "reason": "no_tools_used"}

        # Check for redundant tool calls
        tool_counts: dict[str, int] = {}
        for t in tools_used:
            tool_counts[t] = tool_counts.get(t, 0) + 1

        redundant = sum(max(0, c - 2) for c in tool_counts.values())
        unique_tools = len(tool_counts)

        # Score: more unique tools + less redundancy = better
        score = min(1.0, unique_tools * 0.2 + (1.0 - redundant / max(len(tools_used), 1)) * 0.5)

        return {
            "score": round(score, 4),
            "tools_used": len(tools_used),
            "unique_tools": unique_tools,
            "redundant": redundant,
            "tool_distribution": tool_counts,
        }

    def _evaluate_planning(self, run: AgentRun) -> dict[str, Any]:
        """Evaluate planning quality based on step structure."""
        if not run.steps:
            return {"score": 0.0, "reason": "no_steps"}

        # Check for logical flow
        has_reasoning = any("think" in s.action.lower() or "reason" in s.action.lower() for s in run.steps)
        has_search = any("search" in s.action.lower() or "find" in s.action.lower() for s in run.steps)
        has_action = any(s.tool for s in run.steps)
        has_conclusion = bool(run.final_answer)

        indicators = [has_reasoning, has_search, has_action, has_conclusion]
        score = sum(indicators) / len(indicators)

        # Penalize excessive steps
        if len(run.steps) > 15:
            score *= 0.8

        return {
            "score": round(score, 4),
            "has_reasoning": has_reasoning,
            "has_search": has_search,
            "has_action": has_action,
            "has_conclusion": has_conclusion,
            "step_count": len(run.steps),
        }

    def _evaluate_execution(self, run: AgentRun) -> dict[str, Any]:
        """Evaluate execution success rate."""
        if not run.steps:
            return {"score": 0.0, "success_rate": 0, "total": 0}

        successful = sum(1 for s in run.steps if s.success)
        total = len(run.steps)
        success_rate = successful / total

        return {
            "score": round(success_rate, 4),
            "success_rate": round(success_rate, 4),
            "successful": successful,
            "failed": total - successful,
            "total": total,
        }

    def _evaluate_efficiency(self, run: AgentRun) -> dict[str, Any]:
        """Evaluate execution efficiency."""
        if not run.steps:
            return {"score": 0.5, "reason": "no_steps"}

        # Time per step
        avg_step_time = run.total_duration_ms / max(len(run.steps), 1)

        # Efficiency: fewer steps + faster = better
        step_score = max(0, 1.0 - (len(run.steps) - 3) * 0.05)
        time_score = max(0, 1.0 - avg_step_time / 10000)  # 10s baseline

        score = (step_score + time_score) / 2

        return {
            "score": round(max(0, min(1, score)), 4),
            "avg_step_ms": round(avg_step_time, 1),
            "total_ms": run.total_duration_ms,
            "steps": len(run.steps),
        }

    def _evaluate_error_handling(self, run: AgentRun) -> dict[str, Any]:
        """Evaluate error handling quality."""
        errors = [s for s in run.steps if not s.success]
        if not errors:
            return {"score": 1.0, "errors": 0, "recovered": True}

        # Check if agent recovered from errors
        recovery_found = False
        for i, step in enumerate(run.steps):
            if not step.success and i < len(run.steps) - 1:
                next_step = run.steps[i + 1]
                if next_step.success:
                    recovery_found = True

        score = 0.8 if recovery_found else 0.3

        return {
            "score": round(score, 4),
            "errors": len(errors),
            "recovered": recovery_found,
            "error_messages": [s.error[:100] for s in errors if s.error],
        }

    def _grade(self, score: float) -> str:
        if score > 0.85:
            return "A"
        elif score > 0.7:
            return "B"
        elif score > 0.5:
            return "C"
        elif score > 0.3:
            return "D"
        return "F"
