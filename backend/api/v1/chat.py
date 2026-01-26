"""Chat/conversational interface endpoints."""

import json
from datetime import datetime, timezone
from typing import Annotated, AsyncGenerator, List, Optional
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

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
from backend.db.models.user import User
from backend.db.repositories import ConversationRepository, MessageRepository
from backend.db.session import get_db_session, get_session_factory
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.middleware.rate_limit import limiter, RateLimitConfig
from backend.query.retriever import RetrievalOrchestrator, UserContext, is_self_referential_query
from backend.agents.llm_provider import get_llm_provider
from backend.services.inline_prompts import generate_inline_prompts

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


def get_conversation_repository(
    db: Annotated[AsyncSession, Depends(get_db_session)]
) -> ConversationRepository:
    """Get a ConversationRepository instance."""
    return ConversationRepository(db)


def get_message_repository(
    db: Annotated[AsyncSession, Depends(get_db_session)]
) -> MessageRepository:
    """Get a MessageRepository instance."""
    return MessageRepository(db)


@router.post("", response_model=ChatResponse)
@limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)
async def send_message(
    request: Request,
    chat_request: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    conversation_repo: Annotated[ConversationRepository, Depends(get_conversation_repository)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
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
    if chat_request.conversation_id:
        conversation = await conversation_repo.get_by_id_for_user(
            chat_request.conversation_id,
            current_user.id,
        )
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
    else:
        # Create new conversation
        conversation = await conversation_repo.create_conversation(
            user_id=current_user.id,
            title=chat_request.message[:100],
        )

    # Store user message
    await message_repo.create_user_message(
        conversation_id=conversation.id,
        content=chat_request.message,
    )

    # Initialize services
    graph = await get_neo4j_service()
    llm = get_llm_provider()

    # Create user context for personalized responses
    user_context = UserContext(
        display_name=current_user.display_name or "",
        email=current_user.email or "",
        profession=current_user.profession or "",
        location=current_user.location or "",
        about=current_user.about or "",
    )

    try:
        orchestrator = RetrievalOrchestrator(llm=llm, graph=graph)

        # Detect query type and route appropriately
        message_lower = chat_request.message.lower().strip()

        # Check for self-referential queries first ("who am I?", "tell me about myself", etc.)
        if is_self_referential_query(chat_request.message):
            result = await orchestrator.who_am_i(
                display_name=current_user.display_name,
                email=current_user.email,
                profession=current_user.profession,
                location=current_user.location,
                about=current_user.about,
            )
        elif message_lower.startswith("who is"):
            person_name = chat_request.message[6:].strip().rstrip("?")
            result = await orchestrator.who_is(user_id, person_name, user_context)
        elif message_lower.startswith("how do i know"):
            person_name = chat_request.message[13:].strip().rstrip("?")
            result = await orchestrator.how_do_i_know(user_id, person_name, user_context)
        else:
            result = await orchestrator.query(user_id, chat_request.message, user_context)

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
        await message_repo.create_assistant_message(
            conversation_id=conversation.id,
            content=result.answer,
            evidence_ids=[e.id for e in evidence_items] or None,
            entity_ids=[e.id for e in entities_mentioned] or None,
        )

        # Update conversation timestamp
        await message_repo.update_conversation_timestamp(conversation.id)

        await db.commit()

        # Generate inline prompts for low-confidence entities
        suggested_prompts = generate_inline_prompts(
            entities=[
                {"name": e.name, "type": e.entity_type, "confidence": e.relevance_score, "id": str(e.id)}
                for e in entities_mentioned
            ],
            evidence=[
                {"type": e.source_type, "name": "", "confidence": e.confidence}
                for e in evidence_items
            ],
        )

        return ChatResponse(
            message=result.answer,
            conversation_id=conversation.id,
            evidence=evidence_items,
            entities_mentioned=entities_mentioned,
            confidence_score=result.confidence,
            suggested_prompts=suggested_prompts,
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
    conversation_repo: Annotated[ConversationRepository, Depends(get_conversation_repository)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
) -> StreamingResponse:
    """
    Stream a response token by token.

    Returns a streaming response with newline-delimited JSON chunks.
    Each chunk contains either a token or metadata.
    """
    user_id = str(current_user.id)

    # Get or create conversation
    if chat_request.conversation_id:
        conversation = await conversation_repo.get_by_id_for_user(
            chat_request.conversation_id,
            current_user.id,
        )
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
    else:
        conversation = await conversation_repo.create_conversation(
            user_id=current_user.id,
            title=chat_request.message[:100],
        )

    # Store user message
    await message_repo.create_user_message(
        conversation_id=conversation.id,
        content=chat_request.message,
    )
    await db.commit()

    # Capture values for use in the generator (closures)
    conversation_id = conversation.id
    user_info = {
        "display_name": current_user.display_name,
        "email": current_user.email,
        "profession": current_user.profession,
        "location": current_user.location,
        "about": current_user.about,
    }

    async def generate() -> AsyncGenerator[str, None]:
        graph = await get_neo4j_service()
        llm = get_llm_provider()

        # Create user context for personalized responses (matches non-streaming path)
        user_context = UserContext(
            display_name=user_info.get("display_name") or "",
            email=user_info.get("email") or "",
            profession=user_info.get("profession") or "",
            location=user_info.get("location") or "",
            about=user_info.get("about") or "",
        )

        try:
            orchestrator = RetrievalOrchestrator(llm=llm, graph=graph)

            # Route queries consistently with non-streaming path
            message_stripped = chat_request.message.strip()
            message_lower = message_stripped.lower()
            result = None

            # Check for self-referential queries first ("who am I?", etc.)
            if is_self_referential_query(chat_request.message):
                result = await orchestrator.who_am_i(**user_info)
            # Check for "who is X" queries
            elif message_lower.startswith("who is"):
                person_name = message_stripped[6:].strip().rstrip("?")
                result = await orchestrator.who_is(user_id, person_name, user_context)
            # Check for "how do i know X" queries
            elif message_lower.startswith("how do i know"):
                person_name = message_stripped[13:].strip().rstrip("?")
                result = await orchestrator.how_do_i_know(user_id, person_name, user_context)

            # If we got a result from specialized routing, stream it
            if result is not None:
                # Stream the response in word chunks (not character by character)
                words = result.answer.split()
                for i, word in enumerate(words):
                    # Add space before word except for first word
                    token = word if i == 0 else " " + word
                    chunk = StreamChunk(token=token, done=False)
                    yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                # Build entities from result
                entities = []
                for entity in result.entities_mentioned:
                    if isinstance(entity, dict):
                        entities.append({
                            "name": entity.get("name", ""),
                            "type": entity.get("type", ""),
                            "confidence": entity.get("confidence", 0.5),
                        })

                # Build evidence items from citations
                evidence_items: List[EvidenceItem] = []
                for citation in result.citations:
                    evidence_items.append(
                        EvidenceItem(
                            id=uuid4(),
                            claim=citation.excerpt[:200] if citation.excerpt else "",
                            source_type=citation.source_type,
                            source_date=datetime.now(timezone.utc),
                            source_snippet=citation.excerpt or "",
                            confidence=citation.confidence,
                            extraction_method="retrieval",
                        )
                    )

                # Generate inline prompts for low-confidence entities
                suggested_prompts = generate_inline_prompts(
                    entities=entities,
                    evidence=[],
                )

                # Final chunk with metadata and evidence
                final_chunk = StreamChunk(
                    token="",
                    done=True,
                    conversation_id=conversation_id,
                    entities=entities,
                    confidence=result.confidence,
                    suggested_prompts=suggested_prompts,
                    evidence=evidence_items if evidence_items else None,
                )
                yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
                # Store the response
                async with get_session_factory()() as session:
                    msg_repo = MessageRepository(session)
                    await msg_repo.create_assistant_message(
                        conversation_id=conversation_id,
                        content=result.answer,
                    )
                    await session.commit()
                return

            # General query path - get evidence first
            query_analysis = await orchestrator.analyzer.analyze(chat_request.message)
            evidence = await orchestrator.evidence_retriever.retrieve(
                user_id, query_analysis, chat_request.message
            )

            if not evidence:
                # No evidence found - use conversational response like non-streaming path
                conversational_prompt = f"""You are Continuum, a friendly personal AI assistant who knows the user well.
Think of yourself as a helpful friend with great memory - casual, warm, and genuinely useful.

The user's message doesn't require looking up specific facts, so just have a natural conversation.

YOUR PERSONALITY:
- Warm and friendly, like chatting with a knowledgeable friend
- Casual but helpful - never stuffy or overly formal
- Concise and to the point - no unnecessary filler
- Genuine and honest - if you don't know something, just say so

GUIDELINES:
- Greet them warmly if they're saying hi, and let them know you're happy to help
- For general questions, help them out naturally
- If they ask about their personal data, mention you can help them search through
  their emails, calendar, contacts, and notes - just ask!
- Keep it brief and conversational - no need for formal sign-offs

User message: {chat_request.message}

Respond as a friendly, helpful companion:"""

                full_response = ""
                async for token in llm.generate_stream(
                    prompt=conversational_prompt,
                    temperature=0.7,
                ):
                    full_response += token
                    chunk = StreamChunk(token=token, done=False)
                    yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                # Final chunk
                final_chunk = StreamChunk(
                    token="",
                    done=True,
                    conversation_id=conversation_id,
                    confidence=0.0,  # No evidence backing this response
                )
                yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"

                # Store the conversational response
                async with get_session_factory()() as session:
                    msg_repo = MessageRepository(session)
                    await msg_repo.create_assistant_message(
                        conversation_id=conversation_id,
                        content=full_response,
                    )
                    await session.commit()
                return

            # Format evidence for prompt
            evidence_text = "\n\n".join(
                [f"[{e['type'].upper()}] {json.dumps(e, default=str)}" for e in evidence]
            )

            # Include user context for personalization (matches non-streaming path)
            context_text = user_context.format_context()
            user_name = user_context.get_name()

            prompt = f"""You are answering questions for {user_name} based on their personal knowledge base.

{context_text}

Evidence from their data:
{evidence_text}

Query: {chat_request.message}

Provide a helpful, personalized response:"""

            # Stream response tokens
            full_response = ""
            async for token in llm.generate_stream(
                prompt=prompt,
                system_prompt="You are a helpful personal assistant with access to the user's memories, contacts, and calendar. Address them personally and reference specific details from the evidence.",
                temperature=0.3,
            ):
                full_response += token
                chunk = StreamChunk(token=token, done=False)
                yield json.dumps(chunk.model_dump(mode="json")) + "\n"

            # Calculate confidence (guard against empty evidence)
            avg_confidence = (
                sum(e.get("confidence", 0.5) for e in evidence) / len(evidence)
                if evidence else 0.5
            )

            # Build entities from evidence
            entities = [
                {"name": e.get("name", ""), "type": e.get("type", ""), "confidence": e.get("confidence", 0.5)}
                for e in evidence
                if e.get("type") in ("person", "entity")
            ]

            # Build evidence items from retrieved evidence
            # Evidence can have evidence_content array with actual source details
            evidence_items: List[EvidenceItem] = []
            for e in evidence:
                # Check if this entity has evidence_content with actual sources
                evidence_content = e.get("evidence_content") or e.get("data", {}).get("evidence_content")
                if evidence_content:
                    # Create evidence items from each source in evidence_content
                    for ec in evidence_content:
                        source_type = ec.get("source_type", "unknown")
                        source_date_str = ec.get("source_date")
                        source_date = datetime.now(timezone.utc)
                        if source_date_str:
                            try:
                                source_date = datetime.strptime(source_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                            except ValueError:
                                pass
                        evidence_items.append(
                            EvidenceItem(
                                id=uuid4(),
                                claim=ec.get("text", "")[:200] if ec.get("text") else e.get("name", ""),
                                source_type=source_type,
                                source_date=source_date,
                                source_snippet=ec.get("text", "")[:300] if ec.get("text") else "",
                                confidence=e.get("confidence", 0.5),
                                extraction_method="retrieval",
                            )
                        )
                else:
                    # Fallback for evidence without evidence_content
                    evidence_items.append(
                        EvidenceItem(
                            id=uuid4(),
                            claim=e.get("content", "")[:200] if e.get("content") else e.get("name", ""),
                            source_type=e.get("source_type", e.get("type", "unknown")),
                            source_date=datetime.now(timezone.utc),
                            source_snippet=e.get("content", "") or e.get("name", ""),
                            confidence=e.get("confidence", 0.5),
                            extraction_method="retrieval",
                        )
                    )

            # Generate inline prompts for low-confidence entities
            suggested_prompts = generate_inline_prompts(
                entities=entities,
                evidence=evidence,
            )

            # Final message with metadata and evidence
            final_chunk = StreamChunk(
                token="",
                done=True,
                conversation_id=conversation_id,
                entities=entities,
                confidence=avg_confidence,
                suggested_prompts=suggested_prompts,
                evidence=evidence_items if evidence_items else None,
            )
            yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"

            # Store the complete response using a new session
            async with get_session_factory()() as session:
                msg_repo = MessageRepository(session)
                await msg_repo.create_assistant_message(
                    conversation_id=conversation_id,
                    content=full_response,
                )
                await session.commit()

        except Exception as e:
            logger.error("Streaming error", error=str(e), exc_info=True)
            # Never expose raw error messages to users - could leak sensitive info
            error_chunk = StreamChunk(
                token="I encountered an issue processing your request. Please try again.",
                done=True,
                error=True,  # Distinguish error chunks from successful completion
                conversation_id=conversation_id,
            )
            yield json.dumps(error_chunk.model_dump(mode="json")) + "\n"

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
    conversation_repo: Annotated[ConversationRepository, Depends(get_conversation_repository)],
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Number of items per page"),
) -> ConversationListResponse:
    """
    List all conversations for the current user.
    """
    from backend.api.v1.schemas.common import PaginationMetadata

    # Get total count
    total = await conversation_repo.count_by_user(current_user.id)

    # Get paginated conversations
    conversations = await conversation_repo.list_by_user(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )

    # Build response
    items = [
        ConversationResponse(
            id=conv.id,
            title=conv.title,
            messages=[],  # Don't include messages in list view
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv in conversations
    ]

    return ConversationListResponse(
        items=items,
        pagination=PaginationMetadata.from_pagination(total=total, page=page, page_size=page_size),
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    conversation_repo: Annotated[ConversationRepository, Depends(get_conversation_repository)],
) -> ConversationResponse:
    """
    Get a specific conversation with full message history.
    """
    conversation = await conversation_repo.get_with_messages(
        conversation_id=conversation_id,
        user_id=current_user.id,
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Build message responses
    messages = [
        MessageResponse(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            evidence_ids=msg.evidence_ids or [],
            entity_ids=msg.entity_ids or [],
            created_at=msg.created_at,
        )
        for msg in conversation.messages
    ]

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
    conversation_repo: Annotated[ConversationRepository, Depends(get_conversation_repository)],
) -> DeleteResponse:
    """
    Delete a conversation and all its messages.
    """
    deleted = await conversation_repo.delete_conversation(
        conversation_id=conversation_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    await db.commit()

    return DeleteResponse(
        success=True,
        message="Conversation deleted successfully",
        deleted_id=conversation_id,
    )
