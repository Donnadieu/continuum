"""Chat/conversational interface endpoints."""

import json
from datetime import datetime, timezone
from typing import Annotated, AsyncGenerator, List, Optional
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.api.v1.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationResponse,
    EvidenceItem,
    MessageResponse,
    StreamChunk,
)
from backend.api.v1.schemas.common import DeleteResponse
from backend.api.v1.schemas.entities import EntityBrief
from backend.config import get_settings
from backend.db.models.conversation import Conversation, Message
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.middleware.rate_limit import limiter, RateLimitConfig
from backend.query.retriever import RetrievalOrchestrator
from backend.agents.llm_provider import get_llm_provider

logger = structlog.get_logger()
router = APIRouter()


async def get_neo4j_service() -> Neo4jService:
    """Get a connected Neo4j service instance."""
    settings = get_settings()
    service = Neo4jService(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
    )
    try:
        await service.connect()
    except Exception as e:
        logger.warning("Neo4j connection failed", error=str(e))
    return service


@router.post("", response_model=ChatResponse)
@limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)
async def send_message(
    request: Request,
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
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
    user_id = str(current_user.id)

    # Get or create conversation
    conversation: Optional[Conversation] = None
    if chat_request.conversation_id:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == chat_request.conversation_id)
            .where(Conversation.user_id == current_user.id)
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
    else:
        # Create new conversation
        conversation = Conversation(
            id=uuid4(),
            user_id=current_user.id,
            title=chat_request.message[:100] if len(chat_request.message) > 100 else chat_request.message,
        )
        db.add(conversation)
        await db.flush()

    # Store user message
    user_message = Message(
        id=uuid4(),
        conversation_id=conversation.id,
        role="user",
        content=chat_request.message,
    )
    db.add(user_message)
    await db.flush()

    # Initialize services
    graph = await get_neo4j_service()
    llm = get_llm_provider()

    try:
        orchestrator = RetrievalOrchestrator(llm=llm, graph=graph)

        # Detect query type and route appropriately
        message_lower = chat_request.message.lower().strip()

        if message_lower.startswith("who is"):
            person_name = chat_request.message[6:].strip().rstrip("?")
            result = await orchestrator.who_is(user_id, person_name)
        elif message_lower.startswith("how do i know"):
            person_name = chat_request.message[13:].strip().rstrip("?")
            result = await orchestrator.how_do_i_know(user_id, person_name)
        else:
            result = await orchestrator.query(user_id, chat_request.message)

        # Build evidence items
        evidence_items: List[EvidenceItem] = []
        if chat_request.include_evidence:
            for citation in result.citations:
                evidence_items.append(
                    EvidenceItem(
                        id=uuid4(),
                        claim=result.answer[:200] if result.answer else "",
                        source_type=citation.source_type,
                        source_date=datetime.now(timezone.utc),
                        source_snippet=citation.excerpt or "",
                        confidence=citation.confidence,
                        extraction_method="retrieval",
                    )
                )

        # Build entity briefs
        entities_mentioned: List[EntityBrief] = []
        for entity in result.entities_mentioned:
            if isinstance(entity, dict):
                entities_mentioned.append(
                    EntityBrief(
                        id=uuid4(),
                        name=entity.get("name", entity.get("canonical_name", "Unknown")),
                        entity_type=entity.get("type", entity.get("entity_type", "unknown")),
                        relevance_score=entity.get("confidence", 0.5),
                    )
                )

        # Store assistant response
        evidence_ids = [e.id for e in evidence_items]
        entity_ids = [e.id for e in entities_mentioned]

        assistant_message = Message(
            id=uuid4(),
            conversation_id=conversation.id,
            role="assistant",
            content=result.answer,
            evidence_ids=evidence_ids if evidence_ids else None,
            entity_ids=entity_ids if entity_ids else None,
        )
        db.add(assistant_message)

        # Update conversation timestamp
        conversation.updated_at = datetime.now(timezone.utc)

        await db.commit()

        return ChatResponse(
            message=result.answer,
            conversation_id=conversation.id,
            evidence=evidence_items,
            entities_mentioned=entities_mentioned,
            confidence_score=result.confidence,
        )

    finally:
        if graph.is_connected:
            await graph.close()


@router.post("/stream")
@limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)
async def stream_message(
    request: Request,
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StreamingResponse:
    """
    Stream a response token by token.

    Returns a streaming response with newline-delimited JSON chunks.
    Each chunk contains either a token or metadata.
    """
    user_id = str(current_user.id)

    # Get or create conversation
    conversation: Optional[Conversation] = None
    if chat_request.conversation_id:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.id == chat_request.conversation_id)
            .where(Conversation.user_id == current_user.id)
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
    else:
        conversation = Conversation(
            id=uuid4(),
            user_id=current_user.id,
            title=chat_request.message[:100],
        )
        db.add(conversation)
        await db.flush()

    # Store user message
    user_message = Message(
        id=uuid4(),
        conversation_id=conversation.id,
        role="user",
        content=chat_request.message,
    )
    db.add(user_message)
    await db.commit()

    async def generate() -> AsyncGenerator[str, None]:
        graph = await get_neo4j_service()
        llm = get_llm_provider()

        try:
            orchestrator = RetrievalOrchestrator(llm=llm, graph=graph)

            # Get evidence first
            query_analysis = await orchestrator._analyze_query(chat_request.message)
            evidence = await orchestrator._retrieve_evidence(
                user_id, query_analysis, chat_request.message
            )

            if not evidence:
                chunk = StreamChunk(
                    token="I don't have information about that in my knowledge base.",
                    done=True,
                )
                yield json.dumps(chunk.model_dump()) + "\n"
                return

            # Format evidence for prompt
            evidence_text = "\n\n".join(
                [f"[{e['type'].upper()}] {json.dumps(e, default=str)}" for e in evidence]
            )

            prompt = f"""Generate a helpful response based on this evidence:

{evidence_text}

Query: {chat_request.message}

Response:"""

            # Stream response tokens
            full_response = ""
            async for token in llm.generate_stream(
                prompt=prompt,
                system_prompt="You are a helpful assistant answering from the user's personal knowledge base.",
                temperature=0.3,
            ):
                full_response += token
                chunk = StreamChunk(token=token, done=False)
                yield json.dumps(chunk.model_dump()) + "\n"

            # Calculate confidence
            avg_confidence = (
                sum(e.get("confidence", 0.5) for e in evidence) / len(evidence)
                if evidence
                else 0
            )

            # Build entities from evidence
            entities = [
                {"name": e.get("name", ""), "type": e.get("type", "")}
                for e in evidence
                if e.get("type") in ("person", "entity")
            ]

            # Final message with metadata
            final_chunk = StreamChunk(
                token="",
                done=True,
                entities=entities,
                confidence=avg_confidence,
            )
            yield json.dumps(final_chunk.model_dump()) + "\n"

            # Store the complete response
            async with get_db_session() as session:
                assistant_message = Message(
                    id=uuid4(),
                    conversation_id=conversation.id,
                    role="assistant",
                    content=full_response,
                )
                session.add(assistant_message)
                await session.commit()

        except Exception as e:
            logger.error("Streaming error", error=str(e))
            error_chunk = StreamChunk(
                token=f"Error: {str(e)}",
                done=True,
            )
            yield json.dumps(error_chunk.model_dump()) + "\n"

        finally:
            if graph.is_connected:
                await graph.close()

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
    )


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> ConversationListResponse:
    """
    List all conversations for the current user.
    """
    # Get total count
    from sqlalchemy import func

    count_result = await db.execute(
        select(func.count(Conversation.id)).where(
            Conversation.user_id == current_user.id
        )
    )
    total = count_result.scalar() or 0

    # Get paginated conversations
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    conversations = result.scalars().all()

    # Build response
    items = []
    for conv in conversations:
        items.append(
            ConversationResponse(
                id=conv.id,
                title=conv.title,
                messages=[],  # Don't include messages in list view
                created_at=conv.created_at,
                updated_at=conv.updated_at,
            )
        )

    return ConversationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> ConversationResponse:
    """
    Get a specific conversation with full message history.
    """
    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == conversation_id)
        .where(Conversation.user_id == current_user.id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Build message responses
    messages = []
    for msg in conversation.messages:
        messages.append(
            MessageResponse(
                id=msg.id,
                role=msg.role,
                content=msg.content,
                evidence_ids=msg.evidence_ids or [],
                entity_ids=msg.entity_ids or [],
                created_at=msg.created_at,
            )
        )

    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        messages=messages,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


@router.delete("/conversations/{conversation_id}", response_model=DeleteResponse)
async def delete_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> DeleteResponse:
    """
    Delete a conversation and all its messages.
    """
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .where(Conversation.user_id == current_user.id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    await db.delete(conversation)
    await db.commit()

    return DeleteResponse(
        success=True,
        message="Conversation deleted successfully",
        deleted_id=conversation_id,
    )
