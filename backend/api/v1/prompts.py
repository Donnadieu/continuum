"""Prompts API endpoints for progressive capture."""

from typing import Annotated, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.prompts import (
    ApplyAnswerResponse,
    GeneratePromptsRequest,
    GeneratePromptsResponse,
    PromptCreate,
    PromptListResponse,
    PromptPaginationMetadata,
    PromptRespondRequest,
    PromptResponse,
    PromptSkipRequest,
    PromptStats,
)
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.services.confidence import ConfidenceScoringService
from backend.services.prompt_queue import PromptQueueService

logger = structlog.get_logger()
router = APIRouter()


async def get_prompt_queue(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> PromptQueueService:
    """Dependency to get prompt queue service."""
    return PromptQueueService(db)


async def get_confidence_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> ConfidenceScoringService:
    """Dependency to get confidence scoring service."""
    # Try to connect to Neo4j if available
    neo4j = Neo4jService()
    try:
        await neo4j.connect()
    except Exception as e:
        logger.warning(f"Neo4j connection failed, proceeding without graph: {e}")
        neo4j = None

    return ConfidenceScoringService(session=db, neo4j_service=neo4j)


@router.get("", response_model=PromptListResponse)
async def list_prompts(
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
    prompt_type: Optional[str] = Query(None, description="Filter by prompt type"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(10, ge=1, le=50, description="Number of items per page"),
) -> PromptListResponse:
    """
    List pending prompts for the current user.

    Returns prompts ordered by priority (highest first), then by creation date.
    Only shows prompts that are ready to be displayed (not skipped or expired).
    Supports pagination via page and page_size parameters.
    """
    # Convert page-based pagination to offset-based for the service
    offset = (page - 1) * page_size

    prompts = await prompt_queue.get_pending_prompts(
        user_id=current_user.id,
        limit=page_size,
        offset=offset,
        prompt_type=prompt_type,
    )

    total = await prompt_queue.count_pending_prompts(
        user_id=current_user.id,
        prompt_type=prompt_type,
    )

    return PromptListResponse(
        items=[PromptResponse.model_validate(p) for p in prompts],
        pagination=PromptPaginationMetadata.from_pagination(
            total=total, page=page, page_size=page_size
        ),
    )


@router.get("/stats", response_model=PromptStats)
async def get_prompt_stats(
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
) -> PromptStats:
    """
    Get statistics about prompts for the current user.

    Returns counts of prompts by status and by type.
    """
    stats = await prompt_queue.get_prompt_stats(current_user.id)
    return PromptStats(**stats)


@router.post("/batch", response_model=GeneratePromptsResponse)
async def batch_create_prompts(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: GeneratePromptsRequest = GeneratePromptsRequest(),
) -> GeneratePromptsResponse:
    """
    Batch create prompts for low-confidence entities.

    Analyzes the user's knowledge graph to find entities that need
    verification and creates appropriate prompts in batch.

    This is a noun-based REST endpoint that replaces the old verb-based
    /prompts/generate endpoint.
    """
    confidence_service = await get_confidence_service(db)

    try:
        prompts_created = await confidence_service.generate_prompts_for_user(
            user_id=current_user.id,
            max_prompts=request.max_prompts,
        )
        await db.commit()

        if prompts_created == 0:
            message = "No new prompts needed - your knowledge graph looks good!"
        else:
            message = f"Generated {prompts_created} new prompts for verification"

        return GeneratePromptsResponse(
            prompts_created=prompts_created,
            message=message,
        )
    except Exception as e:
        logger.error(f"Failed to generate prompts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate prompts",
        )


@router.post("", response_model=PromptResponse, status_code=status.HTTP_201_CREATED)
async def create_prompt(
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: PromptCreate,
) -> PromptResponse:
    """
    Manually create a new prompt.

    This is useful for creating custom prompts that aren't auto-generated.
    """
    prompt = await prompt_queue.create_prompt(
        user_id=current_user.id,
        prompt_type=request.prompt_type,
        question=request.question,
        entity_id=request.entity_id,
        entity_type=request.entity_type,
        entity_name=request.entity_name,
        context=request.context,
        options=[opt.model_dump() for opt in request.options] if request.options else None,
        allow_custom=request.allow_custom,
        priority=request.priority,
        expires_in_days=request.expires_in_days,
    )
    await db.commit()

    return PromptResponse.model_validate(prompt)


@router.get("/{prompt_id}", response_model=PromptResponse)
async def get_prompt(
    prompt_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
) -> PromptResponse:
    """
    Get a specific prompt by ID.
    """
    prompt = await prompt_queue.get_prompt_by_id(prompt_id, current_user.id)

    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt not found",
        )

    return PromptResponse.model_validate(prompt)


@router.post("/{prompt_id}/respond", response_model=ApplyAnswerResponse)
async def respond_to_prompt(
    prompt_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: PromptRespondRequest,
) -> ApplyAnswerResponse:
    """
    Submit an answer to a prompt.

    The answer will be:
    1. Recorded in the prompt
    2. Applied to canonical storage
    3. Applied to the Neo4j graph index
    """
    prompt_queue = PromptQueueService(db)

    # Record the answer
    prompt = await prompt_queue.respond_to_prompt(
        prompt_id=prompt_id,
        user_id=current_user.id,
        answer=request.answer,
        custom_input=request.custom_input,
    )

    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt not found",
        )

    # Apply to graph if entity_id exists
    graph_updated = False
    if prompt.entity_id:
        try:
            confidence_service = await get_confidence_service(db)
            graph_updated = await confidence_service.apply_answer_to_graph(
                user_id=current_user.id,
                entity_id=prompt.entity_id,
                prompt_type=prompt.prompt_type,
                answer=request.answer,
                custom_input=request.custom_input,
            )
        except Exception as e:
            logger.error(f"Failed to apply answer to graph: {e}")
            # Don't fail the request, the answer is still recorded

    await db.commit()

    message = "Answer recorded"
    if graph_updated:
        message += " and applied to knowledge graph"

    return ApplyAnswerResponse(
        success=True,
        message=message,
        prompt=PromptResponse.model_validate(prompt),
    )


@router.post("/{prompt_id}/skip", response_model=PromptResponse)
async def skip_prompt(
    prompt_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: PromptSkipRequest = PromptSkipRequest(),
) -> PromptResponse:
    """
    Skip a prompt for later.

    The prompt will reappear after the specified number of hours.
    """
    prompt = await prompt_queue.skip_prompt(
        prompt_id=prompt_id,
        user_id=current_user.id,
        show_after_hours=request.show_after_hours,
    )

    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt not found",
        )

    await db.commit()
    return PromptResponse.model_validate(prompt)


@router.post("/{prompt_id}/dismiss", response_model=PromptResponse)
async def dismiss_prompt(
    prompt_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    prompt_queue: Annotated[PromptQueueService, Depends(get_prompt_queue)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> PromptResponse:
    """
    Permanently dismiss a prompt.

    The prompt will not be shown again.
    """
    prompt = await prompt_queue.dismiss_prompt(
        prompt_id=prompt_id,
        user_id=current_user.id,
    )

    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt not found",
        )

    await db.commit()
    return PromptResponse.model_validate(prompt)
