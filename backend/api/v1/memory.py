"""Memory Dashboard API endpoints.

Provides endpoints for the memory dashboard UI to access:
- Dashboard statistics (people, episodes, relationships counts)
- People listing with search and pagination
- Person details with graph context
- Episode listing with pagination and filtering
- Person verification/correction

This module serves as a facade that combines routers from:
- memory_stats.py - Dashboard statistics endpoint
- memory_people.py - People listing and details endpoints
- memory_people_verify.py - Person verification endpoint
- memory_episodes.py - Episode listing endpoint
"""

from fastapi import APIRouter

from backend.api.v1.memory_episodes import router as episodes_router
from backend.api.v1.memory_health import router as health_router
from backend.api.v1.memory_people import router as people_router
from backend.api.v1.memory_people_verify import router as people_verify_router
from backend.api.v1.memory_stats import router as stats_router

# Main router that includes all memory sub-routers
router = APIRouter()

# Include all sub-routers
router.include_router(stats_router)
router.include_router(health_router)
router.include_router(people_router)
router.include_router(people_verify_router)
router.include_router(episodes_router)

# Re-export for backward compatibility
__all__ = ["router"]
