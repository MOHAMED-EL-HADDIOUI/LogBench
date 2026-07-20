"""LLM-as-Judge background worker."""

from __future__ import annotations

import logging

from logbench.config import AppConfig
from logbench.judge.llm_judge import LLMJudge
from logbench.storage.sqlite import SQLiteStorage
from logbench.workers.base import task

logger = logging.getLogger(__name__)


@task(max_retries=2)
async def judge_task() -> dict:
    """Background task: judge all clusters using LLM."""
    config = AppConfig()
    storage = SQLiteStorage(config.storage.sqlite_path)

    clusters = storage.list_clusters()
    traces = storage.list_traces(limit=50000)

    if not clusters:
        logger.info("No clusters to judge")
        return {"judged": 0}

    judge = LLMJudge(config.judge)
    judgments = judge.judge_clusters(clusters, traces)

    for j in judgments:
        storage.save_judgment(j)

    logger.info("Judged %d clusters", len(judgments))
    return {"judged": len(judgments)}
