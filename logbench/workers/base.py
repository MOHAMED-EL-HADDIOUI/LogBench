"""Base worker configuration with retry logic and task queue abstraction."""

from __future__ import annotations

import asyncio
import functools
import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


class TaskQueue:
    """In-memory async task queue (swap for Redis/Celery in production)."""

    def __init__(self, max_retries: int = 3, backoff_factor: float = 2.0) -> None:
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self._queue: asyncio.Queue[tuple[Callable, tuple, dict, int]] = asyncio.Queue()
        self._results: dict[str, Any] = {}
        self._dead_letter: list[dict[str, Any]] = []
        self._running = False
        self._worker_task: asyncio.Task | None = None

    async def enqueue(self, task_fn: Callable, *args: Any, **kwargs: Any) -> str:
        """Enqueue a task. Returns task ID."""
        import uuid

        task_id = str(uuid.uuid4())[:8]
        await self._queue.put((task_fn, args, kwargs, 0))
        logger.info("Enqueued task %s: %s", task_id, task_fn.__name__)
        return task_id

    async def start(self) -> None:
        """Start the worker loop."""
        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())
        logger.info("Task queue worker started")

    async def stop(self) -> None:
        """Stop the worker loop."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
        logger.info("Task queue worker stopped")

    async def _worker_loop(self) -> None:
        while self._running:
            try:
                task_fn, args, kwargs, retry_count = await asyncio.wait_for(
                    self._queue.get(), timeout=1.0
                )
            except TimeoutError:
                continue

            try:
                await task_fn(*args, **kwargs)
                logger.info("Task completed: %s", task_fn.__name__)
            except Exception as e:
                if retry_count < self.max_retries:
                    delay = self.backoff_factor**retry_count
                    logger.warning(
                        "Task %s failed (retry %d/%d in %.1fs): %s",
                        task_fn.__name__, retry_count + 1, self.max_retries, delay, e,
                    )
                    await asyncio.sleep(delay)
                    await self._queue.put((task_fn, args, kwargs, retry_count + 1))
                else:
                    logger.error("Task %s failed permanently: %s", task_fn.__name__, e)
                    self._dead_letter.append({
                        "task": task_fn.__name__,
                        "error": str(e),
                        "args": str(args),
                    })


# Global task queue instance
task_queue = TaskQueue()


def task(max_retries: int = 3, backoff_factor: float = 2.0):
    """Decorator to mark a function as an async task with retry logic."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_error = None
            for attempt in range(max_retries + 1):
                try:
                    return await fn(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        delay = backoff_factor**attempt
                        logger.warning(
                            "Task %s attempt %d failed, retrying in %.1fs: %s",
                            fn.__name__, attempt + 1, delay, e,
                        )
                        await asyncio.sleep(delay)
            raise last_error  # type: ignore[misc]

        wrapper._is_task = True  # type: ignore[attr-defined]
        return wrapper

    return decorator
