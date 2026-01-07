"""Chat/conversational interface endpoints."""

from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from backend.api.v1.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationResponse,
)
from backend.api.v1.schemas.common import DeleteResponse
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.middleware.rate_limit import limiter, RateLimitConfig

logger = structlog.get_logger()
router = APIRouter()


@router.post("", response_model=ChatResponse)
@limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)
async def send_message(
    request_obj: Request,
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ChatResponse:
    """
    Send a message and get an evidence-backed response.

    This is the core conversational interface. The AI will:
    1. Understand your query
    2. Search your personal data for relevant information
    3. Generate a response with inline citations
    4. Verify all claims have supporting evidence

    Example queries:
    - "Who is Sarah Chen?"
    - "When did I last meet with the Acme team?"
    - "What do I know about Project X?"
    - "Catch me up on my relationship with John"
    """
    # TODO: Implement the full chat pipeline
    # 1. Query Understanding (parse intent, extract entities)
    # 2. Structured Search (query entities, relationships)
    # 3. Vector Search (semantic similarity on embeddings)
    # 4. Evidence Assembly (gather all relevant evidence)
    # 5. Narrative Generation (LLM generates response with citations)
    # 6. Provenance Validation (verify all claims have evidence)
    # 7. Return response with evidence

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Chat not yet implemented. Coming in Phase 5!",
    )


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> List[ConversationResponse]:
    """
    List all conversations for the current user.
    """
    # TODO: Implement conversation listing
    return []


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ConversationResponse:
    """
    Get a specific conversation with full message history.
    """
    # TODO: Implement conversation retrieval
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Conversation not found",
    )


@router.delete("/conversations/{conversation_id}", response_model=DeleteResponse)
async def delete_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> DeleteResponse:
    """
    Delete a conversation.
    """
    # TODO: Implement conversation deletion
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Conversation deletion not yet implemented",
    )
