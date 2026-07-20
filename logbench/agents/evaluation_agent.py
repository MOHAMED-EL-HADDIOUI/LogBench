"""Autonomous evaluation agent — analyzes results, detects issues, recommends fixes."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from logbench.agents.analyzer import ResultAnalyzer
from logbench.agents.optimizer import CoverageOptimizer
from logbench.agents.recommendation import RecommendationEngine
from logbench.config import AppConfig
from logbench.models import RegressionResult
from logbench.storage.sqlite import SQLiteStorage

logger = logging.getLogger(__name__)


class EvaluationAgent:
    """Autonomous agent that analyzes evaluation results and recommends improvements."""

    def __init__(self, config: AppConfig | None = None) -> None:
        self.config = config or AppConfig()
        self.storage = SQLiteStorage(self.config.storage.sqlite_path)
        self.analyzer = ResultAnalyzer(self.config)
        self.optimizer = CoverageOptimizer(self.config)
        self.recommender = RecommendationEngine(self.config)

    def run_weekly_analysis(self) -> dict[str, Any]:
        """Run the full weekly autonomous analysis cycle."""
        logger.info("Starting weekly autonomous analysis")

        clusters = self.storage.list_clusters()
        traces = self.storage.list_traces(limit=100000)
        regressions = self.storage.list_regressions()

        judgments = []
        for c in clusters:
            j = self.storage.get_judgment(c.cluster_id)
            if j:
                judgments.append(j)

        # Step 1: Analyze current state
        analysis = self.analyzer.analyze(clusters, judgments, traces)

        # Step 2: Check for regressions
        regression_issues = self.analyzer.detect_regression_issues(regressions)

        # Step 3: Optimize coverage
        coverage_gaps = self.optimizer.find_gaps(clusters, judgments, traces)

        # Step 4: Generate recommendations
        recommendations = self.recommender.generate(
            analysis=analysis,
            regression_issues=regression_issues,
            coverage_gaps=coverage_gaps,
            clusters=clusters,
            judgments=judgments,
        )

        # Step 5: Build report
        report = {
            "timestamp": datetime.now(UTC).isoformat(),
            "summary": analysis["summary"],
            "regression_issues": regression_issues,
            "coverage_gaps": coverage_gaps,
            "recommendations": recommendations,
            "health_score": self._compute_health_score(analysis, regression_issues, coverage_gaps),
        }

        logger.info(
            "Analysis complete: health=%d, issues=%d, recommendations=%d",
            report["health_score"],
            len(regression_issues),
            len(recommendations),
        )
        return report

    def analyze_single_regression(self, regression: RegressionResult) -> dict[str, Any]:
        """Deep-dive analysis of a specific regression."""
        return self.analyzer.analyze_regression(regression)

    def _compute_health_score(
        self, analysis: dict, regressions: list, gaps: list
    ) -> int:
        """Compute overall platform health score (0-100)."""
        score = 100
        score -= len(regressions) * 10
        score -= len(gaps) * 5
        avg_quality = analysis.get("avg_quality", 5)
        if avg_quality < 5:
            score -= 20
        elif avg_quality < 7:
            score -= 10
        hallucination_rate = analysis.get("hallucination_rate", 0)
        if hallucination_rate > 0.1:
            score -= 25
        elif hallucination_rate > 0.05:
            score -= 15
        return max(0, min(100, score))
