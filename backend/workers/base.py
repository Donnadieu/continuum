"""Base worker class and task infrastructure.

Provides the foundation for background task execution using asyncio.
Supports immediate tasks, scheduled tasks, and deferred tasks.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Status of a background task."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    """Represents a background task.

    Attributes:
        id: Unique task identifier
        name: Human-readable task name
        func: Async function to execute
        args: Positional arguments
        kwargs: Keyword arguments
        status: Current task status
        result: Task result (if completed)
        error: Error message (if failed)
        created_at: When task was created
        started_at: When task started executing
        completed_at: When task completed
        retry_count: Number of retry attempts
        max_retries: Maximum retry attempts allowed
    """
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    func: Optional[Callable[..., Awaitable[Any]]] = None
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3


class TaskRegistry:
    """Registry of available task handlers.

    Task handlers are registered with a name and can be looked up
    to create Task instances.
    """

    def __init__(self):
        self._handlers: Dict[str, Callable[..., Awaitable[Any]]] = {}

    def register(
        self,
        name: str,
        handler: Optional[Callable[..., Awaitable[Any]]] = None,
    ) -> Callable:
        """Register a task handler.

        Can be used as a decorator or called directly.

        Args:
            name: Unique name for the task
            handler: Async function to handle the task

        Returns:
            The handler function (for decorator usage)
        """
        def decorator(func: Callable[..., Awaitable[Any]]) -> Callable:
            self._handlers[name] = func
            logger.debug(f"Registered task handler: {name}")
            return func

        if handler is not None:
            return decorator(handler)
        return decorator

    def get(self, name: str) -> Optional[Callable[..., Awaitable[Any]]]:
        """Get a registered task handler by name."""
        return self._handlers.get(name)

    def list_tasks(self) -> List[str]:
        """List all registered task names."""
        return list(self._handlers.keys())


# Global task registry
task_registry = TaskRegistry()


class BackgroundWorker:
    """Background worker for executing async tasks.

    Manages a queue of tasks and executes them asynchronously.
    Supports task cancellation, retry logic, and graceful shutdown.

    Attributes:
        name: Worker name for logging
        max_concurrent: Maximum concurrent tasks
        is_running: Whether worker is currently running
    """

    def __init__(
        self,
        name: str = "worker",
        max_concurrent: int = 5,
        registry: Optional[TaskRegistry] = None,
    ):
        """Initialize background worker.

        Args:
            name: Worker name for logging
            max_concurrent: Maximum concurrent tasks
            registry: Task registry (uses global if not provided)
        """
        self.name = name
        self.max_concurrent = max_concurrent
        self.registry = registry or task_registry
        self._queue: asyncio.Queue[Task] = asyncio.Queue()
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._completed_tasks: Dict[str, Task] = {}
        self._is_running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._semaphore: Optional[asyncio.Semaphore] = None

    @property
    def is_running(self) -> bool:
        """Check if worker is running."""
        return self._is_running

    async def start(self) -> None:
        """Start the background worker."""
        if self._is_running:
            logger.warning(f"Worker {self.name} is already running")
            return

        self._is_running = True
        self._semaphore = asyncio.Semaphore(self.max_concurrent)
        self._worker_task = asyncio.create_task(self._run_loop())
        logger.info(f"Background worker {self.name} started")

    async def stop(self, timeout: float = 30.0) -> None:
        """Stop the background worker gracefully.

        Args:
            timeout: Maximum seconds to wait for tasks to complete
        """
        if not self._is_running:
            return

        self._is_running = False

        # Cancel running tasks
        for task_id, asyncio_task in list(self._running_tasks.items()):
            asyncio_task.cancel()
            try:
                await asyncio.wait_for(asyncio_task, timeout=5.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                logger.warning(f"Task {task_id} cancelled forcefully")

        # Cancel worker loop
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

        self._running_tasks.clear()
        logger.info(f"Background worker {self.name} stopped")

    async def submit(
        self,
        task_name: str,
        *args,
        **kwargs,
    ) -> str:
        """Submit a task for execution.

        Args:
            task_name: Name of registered task handler
            *args: Positional arguments for task
            **kwargs: Keyword arguments for task

        Returns:
            Task ID

        Raises:
            ValueError: If task_name is not registered
        """
        handler = self.registry.get(task_name)
        if handler is None:
            raise ValueError(f"Unknown task: {task_name}")

        task = Task(
            name=task_name,
            func=handler,
            args=args,
            kwargs=kwargs,
        )

        await self._queue.put(task)
        logger.debug(f"Submitted task {task.id}: {task_name}")
        return task.id

    async def submit_task(self, task: Task) -> str:
        """Submit a pre-created task for execution.

        Args:
            task: Task instance to execute

        Returns:
            Task ID
        """
        await self._queue.put(task)
        logger.debug(f"Submitted task {task.id}: {task.name}")
        return task.id

    def get_task_status(self, task_id: str) -> Optional[Task]:
        """Get task status by ID.

        Args:
            task_id: Task ID to look up

        Returns:
            Task instance or None if not found
        """
        return self._completed_tasks.get(task_id)

    async def _run_loop(self) -> None:
        """Main worker loop that processes tasks from queue."""
        while self._is_running:
            try:
                # Wait for task with timeout to allow shutdown check
                try:
                    task = await asyncio.wait_for(
                        self._queue.get(),
                        timeout=1.0,
                    )
                except asyncio.TimeoutError:
                    continue

                # Execute task with semaphore for concurrency control
                async def execute_with_semaphore(t: Task):
                    async with self._semaphore:
                        await self._execute_task(t)

                asyncio_task = asyncio.create_task(execute_with_semaphore(task))
                self._running_tasks[task.id] = asyncio_task

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {self.name} loop error: {e}")

    async def _execute_task(self, task: Task) -> None:
        """Execute a single task with retry logic.

        Args:
            task: Task to execute
        """
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now(timezone.utc)

        try:
            # Execute the task function
            task.result = await task.func(*task.args, **task.kwargs)
            task.status = TaskStatus.COMPLETED
            logger.info(f"Task {task.id} ({task.name}) completed successfully")

        except asyncio.CancelledError:
            task.status = TaskStatus.CANCELLED
            task.error = "Task was cancelled"
            logger.warning(f"Task {task.id} ({task.name}) was cancelled")
            raise

        except Exception as e:
            task.error = str(e)

            # Retry logic
            if task.retry_count < task.max_retries:
                task.retry_count += 1
                task.status = TaskStatus.PENDING
                logger.warning(
                    f"Task {task.id} ({task.name}) failed, retry {task.retry_count}/{task.max_retries}: {e}"
                )
                # Re-queue for retry
                await self._queue.put(task)
                return

            task.status = TaskStatus.FAILED
            logger.error(f"Task {task.id} ({task.name}) failed permanently: {e}")

        finally:
            task.completed_at = datetime.now(timezone.utc)
            self._completed_tasks[task.id] = task
            self._running_tasks.pop(task.id, None)

    def pending_count(self) -> int:
        """Get number of pending tasks in queue."""
        return self._queue.qsize()

    def running_count(self) -> int:
        """Get number of currently running tasks."""
        return len(self._running_tasks)
