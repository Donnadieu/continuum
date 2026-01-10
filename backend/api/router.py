"""Main API router that aggregates all versioned routes."""

from fastapi import APIRouter

from backend.api.v1 import auth, chat, entities, evidence, export, facts, integrations, memory, onboarding, prompts, sync

api_router = APIRouter()

# V1 API routes
api_router.include_router(auth.router, prefix="/v1/auth", tags=["auth"])
api_router.include_router(onboarding.router, prefix="/v1/onboarding", tags=["onboarding"])
api_router.include_router(integrations.router, prefix="/v1/integrations", tags=["integrations"])
api_router.include_router(entities.router, prefix="/v1/entities", tags=["entities"])
api_router.include_router(evidence.router, prefix="/v1/evidence", tags=["evidence"])
api_router.include_router(chat.router, prefix="/v1/chat", tags=["chat"])
api_router.include_router(sync.router, prefix="/v1/sync", tags=["sync"])
api_router.include_router(export.router, prefix="/v1/export", tags=["export"])
api_router.include_router(memory.router, prefix="/v1/memory", tags=["memory"])
api_router.include_router(prompts.router, prefix="/v1/prompts", tags=["prompts"])
api_router.include_router(facts.router, prefix="/v1/facts", tags=["facts"])
