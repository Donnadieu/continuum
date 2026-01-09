"""Background workers for async task processing.

This module provides infrastructure for running background tasks
using Python's asyncio without external dependencies like Celery.

Workers handle:
- Data ingestion from integrations
- Embedding generation
- Relationship inference
- Prompt expiration
- Graph maintenance
"""

from backend.workers.base import BackgroundWorker, TaskRegistry, Task, TaskStatus, task_registry
from backend.workers.scheduler import TaskScheduler

__all__ = [
    "BackgroundWorker",
    "TaskRegistry",
    "Task",
    "TaskStatus",
    "TaskScheduler",
    "task_registry",
]
