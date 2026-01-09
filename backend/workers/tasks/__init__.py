"""Background task implementations.

This module registers task handlers that can be scheduled
or submitted to the background worker.
"""

from backend.workers.tasks.cleanup import register_cleanup_tasks
from backend.workers.tasks.sync import register_sync_tasks
from backend.workers.tasks.graph import register_graph_tasks


def register_all_tasks() -> None:
    """Register all task handlers with the global registry."""
    register_cleanup_tasks()
    register_sync_tasks()
    register_graph_tasks()


__all__ = [
    "register_all_tasks",
    "register_cleanup_tasks",
    "register_sync_tasks",
    "register_graph_tasks",
]
