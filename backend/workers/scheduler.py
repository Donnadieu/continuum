"""Task scheduler for periodic and deferred tasks.

Provides cron-like scheduling for recurring tasks and support
for deferred (delayed) task execution.
"""

import asyncio
import structlog
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional
from uuid import uuid4

from backend.workers.base import BackgroundWorker, Task, task_registry

logger = structlog.get_logger(__name__)


@dataclass
class ScheduledTask:
    """A task scheduled to run at specific intervals.

    Attributes:
        id: Unique identifier
        name: Task name from registry
        interval_seconds: Seconds between executions
        args: Positional arguments for task
        kwargs: Keyword arguments for task
        last_run: When task last ran
        next_run: When task will run next
        run_immediately: Whether to run on startup
        enabled: Whether task is enabled
    """
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    interval_seconds: int = 3600  # Default 1 hour
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_immediately: bool = False
    enabled: bool = True


@dataclass
class DeferredTask:
    """A task scheduled to run after a delay.

    Attributes:
        id: Unique identifier
        name: Task name from registry
        args: Positional arguments for task
        kwargs: Keyword arguments for task
        run_at: When to execute the task
    """
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    run_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class TaskScheduler:
    """Scheduler for periodic and deferred tasks.

    Manages scheduled tasks that run at intervals and deferred
    tasks that run after a delay.

    Attributes:
        worker: Background worker for task execution
        is_running: Whether scheduler is running
    """

    def __init__(
        self,
        worker: Optional[BackgroundWorker] = None,
    ):
        """Initialize task scheduler.

        Args:
            worker: Background worker for execution (creates one if not provided)
        """
        self.worker = worker or BackgroundWorker(name="scheduler-worker")
        self._scheduled_tasks: Dict[str, ScheduledTask] = {}
        self._deferred_tasks: Dict[str, DeferredTask] = {}
        self._is_running = False
        self._scheduler_task: Optional[asyncio.Task] = None
        self._check_interval = 10  # Check for tasks every 10 seconds

    @property
    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._is_running

    async def start(self) -> None:
        """Start the scheduler."""
        if self._is_running:
            logger.warning("Scheduler is already running")
            return

        # Start the worker if not running
        if not self.worker.is_running:
            await self.worker.start()

        self._is_running = True
        self._scheduler_task = asyncio.create_task(self._run_loop())
        logger.info("Task scheduler started")

        # Run immediate tasks
        for task in self._scheduled_tasks.values():
            if task.run_immediately and task.enabled:
                await self._submit_scheduled_task(task)

    async def stop(self, timeout: float = 30.0) -> None:
        """Stop the scheduler gracefully.

        Args:
            timeout: Maximum seconds to wait
        """
        if not self._is_running:
            return

        self._is_running = False

        # Cancel scheduler loop
        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass

        # Stop worker
        await self.worker.stop(timeout=timeout)
        logger.info("Task scheduler stopped")

    def schedule(
        self,
        task_name: str,
        interval_seconds: int,
        *args,
        run_immediately: bool = False,
        enabled: bool = True,
        **kwargs,
    ) -> str:
        """Schedule a task to run at intervals.

        Args:
            task_name: Name of registered task handler
            interval_seconds: Seconds between executions
            *args: Positional arguments for task
            run_immediately: Whether to run on startup
            enabled: Whether task is enabled
            **kwargs: Keyword arguments for task

        Returns:
            Scheduled task ID
        """
        scheduled = ScheduledTask(
            name=task_name,
            interval_seconds=interval_seconds,
            args=args,
            kwargs=kwargs,
            run_immediately=run_immediately,
            enabled=enabled,
            next_run=datetime.now(timezone.utc) + timedelta(seconds=interval_seconds),
        )

        self._scheduled_tasks[scheduled.id] = scheduled
        logger.info("Scheduled task", task_id=scheduled.id, task_name=task_name, interval_seconds=interval_seconds)
        return scheduled.id

    def schedule_hourly(
        self,
        task_name: str,
        *args,
        run_immediately: bool = False,
        **kwargs,
    ) -> str:
        """Schedule a task to run hourly."""
        return self.schedule(
            task_name, 3600, *args,
            run_immediately=run_immediately, **kwargs
        )

    def schedule_daily(
        self,
        task_name: str,
        *args,
        run_immediately: bool = False,
        **kwargs,
    ) -> str:
        """Schedule a task to run daily."""
        return self.schedule(
            task_name, 86400, *args,
            run_immediately=run_immediately, **kwargs
        )

    def schedule_every_minutes(
        self,
        task_name: str,
        minutes: int,
        *args,
        run_immediately: bool = False,
        **kwargs,
    ) -> str:
        """Schedule a task to run every N minutes."""
        return self.schedule(
            task_name, minutes * 60, *args,
            run_immediately=run_immediately, **kwargs
        )

    def defer(
        self,
        task_name: str,
        delay_seconds: int,
        *args,
        **kwargs,
    ) -> str:
        """Schedule a task to run after a delay.

        Args:
            task_name: Name of registered task handler
            delay_seconds: Seconds to wait before execution
            *args: Positional arguments for task
            **kwargs: Keyword arguments for task

        Returns:
            Deferred task ID
        """
        deferred = DeferredTask(
            name=task_name,
            args=args,
            kwargs=kwargs,
            run_at=datetime.now(timezone.utc) + timedelta(seconds=delay_seconds),
        )

        self._deferred_tasks[deferred.id] = deferred
        logger.debug("Deferred task", task_id=deferred.id, task_name=task_name, delay_seconds=delay_seconds)
        return deferred.id

    def cancel_scheduled(self, task_id: str) -> bool:
        """Cancel a scheduled task.

        Args:
            task_id: Scheduled task ID

        Returns:
            True if task was found and cancelled
        """
        if task_id in self._scheduled_tasks:
            del self._scheduled_tasks[task_id]
            logger.info("Cancelled scheduled task", task_id=task_id)
            return True
        return False

    def cancel_deferred(self, task_id: str) -> bool:
        """Cancel a deferred task.

        Args:
            task_id: Deferred task ID

        Returns:
            True if task was found and cancelled
        """
        if task_id in self._deferred_tasks:
            del self._deferred_tasks[task_id]
            logger.debug("Cancelled deferred task", task_id=task_id)
            return True
        return False

    def enable_scheduled(self, task_id: str) -> bool:
        """Enable a scheduled task."""
        if task_id in self._scheduled_tasks:
            self._scheduled_tasks[task_id].enabled = True
            return True
        return False

    def disable_scheduled(self, task_id: str) -> bool:
        """Disable a scheduled task."""
        if task_id in self._scheduled_tasks:
            self._scheduled_tasks[task_id].enabled = False
            return True
        return False

    def list_scheduled(self) -> List[ScheduledTask]:
        """List all scheduled tasks."""
        return list(self._scheduled_tasks.values())

    def list_deferred(self) -> List[DeferredTask]:
        """List all pending deferred tasks."""
        return list(self._deferred_tasks.values())

    async def _run_loop(self) -> None:
        """Main scheduler loop."""
        while self._is_running:
            try:
                now = datetime.now(timezone.utc)

                # Check scheduled tasks
                for task in list(self._scheduled_tasks.values()):
                    if not task.enabled:
                        continue

                    if task.next_run and task.next_run <= now:
                        await self._submit_scheduled_task(task)
                        task.last_run = now
                        task.next_run = now + timedelta(seconds=task.interval_seconds)

                # Check deferred tasks
                for task_id, task in list(self._deferred_tasks.items()):
                    if task.run_at <= now:
                        await self._submit_deferred_task(task)
                        del self._deferred_tasks[task_id]

                # Wait before next check
                await asyncio.sleep(self._check_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Scheduler loop error", error=str(e))
                await asyncio.sleep(self._check_interval)

    async def _submit_scheduled_task(self, task: ScheduledTask) -> None:
        """Submit a scheduled task for execution."""
        try:
            await self.worker.submit(task.name, *task.args, **task.kwargs)
            logger.debug("Submitted scheduled task", task_name=task.name)
        except Exception as e:
            logger.error("Failed to submit scheduled task", task_name=task.name, error=str(e))

    async def _submit_deferred_task(self, task: DeferredTask) -> None:
        """Submit a deferred task for execution."""
        try:
            await self.worker.submit(task.name, *task.args, **task.kwargs)
            logger.debug("Submitted deferred task", task_name=task.name)
        except Exception as e:
            logger.error("Failed to submit deferred task", task_name=task.name, error=str(e))
