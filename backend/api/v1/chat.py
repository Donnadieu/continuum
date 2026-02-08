"""Chat/conversational interface endpoints."""

import asyncio
import json
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from fastapi import File as FastAPIFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.llm_provider import get_llm_provider
from backend.api.v1.schemas.chat import (
    AttachmentResponse,
    ChatRequest,
    ConversationListResponse,
    ConversationResponse,
    EvidenceItem,
    FeedbackRequest,
    FeedbackResponse,
    MessageResponse,
    MessageUpdateRequest,
    StreamChunk,
)
from backend.api.v1.schemas.common import DeleteResponse
from backend.config import get_settings
from backend.db.models.user import User
from backend.db.repositories import (
    AttachmentRepository,
    ConversationRepository,
    MessageFeedbackRepository,
    MessageRepository,
)
from backend.db.repositories.prompts import PromptRepository
from backend.db.session import get_db_session, get_session_factory
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.middleware.rate_limit import RateLimitConfig, limiter
from backend.query.retriever import RetrievalOrchestrator, UserContext
from backend.services.inline_prompts import generate_inline_prompts
from backend.services.memory_extractor import extract_memories_async
from backend.services.user_fact_extractor import extract_self_fact, extract_user_relationship_fact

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


def get_feedback_repository(
    db: Annotated[AsyncSession, Depends(get_db_session)]
) -> MessageFeedbackRepository:
    """Get a MessageFeedbackRepository instance."""
    return MessageFeedbackRepository(db)


def get_attachment_repository(
    db: Annotated[AsyncSession, Depends(get_db_session)]
) -> AttachmentRepository:
    """Get an AttachmentRepository instance."""
    return AttachmentRepository(db)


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

    # Get conversation history for multi-turn context (before adding new message)
    conversation_history = []
    if chat_request.conversation_id:
        conv_with_msgs = await conversation_repo.get_with_messages(
            conversation_id=conversation.id,
            user_id=current_user.id,
        )
        if conv_with_msgs and conv_with_msgs.messages:
            # Get last N messages for context (avoid token limits)
            settings = get_settings()
            recent_messages = conv_with_msgs.messages[-settings.chat_history_limit:]
            conversation_history = [
                {"role": msg.role, "content": msg.content}
                for msg in recent_messages
            ]

    # Extract text from attachments if provided
    attachment_context = ""
    if chat_request.attachment_ids:
        from backend.services.attachment_service import extract_text_content
        attachment_repo = AttachmentRepository(db)
        attachments = await attachment_repo.get_by_ids_for_user(
            chat_request.attachment_ids, current_user.id
        )
        for att in attachments:
            text = await extract_text_content(att.storage_path, att.mime_type)
            if text and not text.startswith("["):
                attachment_context += f"\n\n--- Attachment: {att.filename} ---\n{text}"

    # Store user message
    user_msg = await message_repo.create_user_message(
        conversation_id=conversation.id,
        content=chat_request.message,
    )
    await db.commit()

    # Capture values for use in the generator (closures)
    conversation_id = conversation.id
    user_message_id = user_msg.id
    conv_history = conversation_history  # Closure capture
    att_context = attachment_context  # Closure capture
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

        async def store_assistant_response(content: str) -> UUID:
            """Store assistant message in a new session. Returns the message ID."""
            async with get_session_factory()() as session:
                msg_repo = MessageRepository(session)
                msg = await msg_repo.create_assistant_message(
                    conversation_id=conversation_id,
                    content=content,
                )
                await session.commit()
                return msg.id

        try:
            orchestrator = RetrievalOrchestrator(llm=llm, graph=graph)

            # Build query message with attachment context if available
            query_message = chat_request.message
            if att_context:
                query_message = f"{chat_request.message}\n{att_context}"

            # Step 1: Analyze the query to understand intent
            query_analysis = await orchestrator.analyzer.analyze(query_message)
            query_type = query_analysis.get("query_type", "general")
            logger.debug("stream_query_analysis", query_type=query_type, entities=query_analysis.get("entities"))

            # Step 2: Handle special query types that return complete responses
            # (greetings, self-referential, who_is, how_do_i_know)
            if query_type in ("greeting", "self_referential", "who_is", "how_do_i_know"):
                # Use the unified query method for all intent types
                result = await orchestrator.query(user_id, chat_request.message, user_context)

                # Stream the response in word chunks
                words = result.answer.split()
                for i, word in enumerate(words):
                    token = word if i == 0 else " " + word
                    chunk = StreamChunk(token=token, done=False)
                    yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                # Build entities from query analysis and result
                entities = []
                seen_names: set[str] = set()

                # Add entities from query analysis
                for entity_name in query_analysis.get("entities", []):
                    if entity_name and entity_name.lower() not in seen_names:
                        entities.append({
                            "name": entity_name,
                            "type": "person",
                            "confidence": 0.5,
                        })
                        seen_names.add(entity_name.lower())

                # Add entities from result
                for entity in result.entities_mentioned:
                    if isinstance(entity, dict):
                        name = entity.get("name", "")
                        if name and name.lower() not in seen_names:
                            entities.append({
                                "name": name,
                                "type": entity.get("type", "person"),
                                "confidence": entity.get("confidence", 0.5),
                            })
                            seen_names.add(name.lower())

                # Build evidence items from citations
                evidence_items: list[EvidenceItem] = []
                for citation in result.citations:
                    evidence_items.append(
                        EvidenceItem(
                            id=uuid4(),
                            claim=citation.excerpt[:200] if citation.excerpt else "",
                            source_type=citation.source_type,
                            source_date=datetime.now(UTC),
                            source_snippet=citation.excerpt or "",
                            confidence=citation.confidence,
                            extraction_method="retrieval",
                        )
                    )

                # Check for already answered prompts to avoid re-showing
                answered_names = []
                async with get_session_factory()() as session:
                    prompt_repo = PromptRepository(session)
                    for entity in entities:
                        entity_name = entity.get("name", "")
                        if entity_name:
                            has_answer = await prompt_repo.has_answered_prompt_for_entity(
                                user_id=UUID(user_id),
                                entity_name=entity_name,
                                prompt_type="relationship",
                            )
                            logger.info(
                                "Checked prompt status",
                                entity_name=entity_name,
                                has_answer=has_answer,
                            )
                            if has_answer:
                                answered_names.append(entity_name)

                logger.info(
                    "Generating inline prompts",
                    entities=entities,
                    answered_names=answered_names,
                )

                # Generate inline prompts for low-confidence entities (excluding answered)
                suggested_prompts = generate_inline_prompts(
                    entities=entities,
                    evidence=[],
                    answered_entity_names=answered_names,
                )

                logger.info(
                    "Generated prompts",
                    prompt_count=len(suggested_prompts),
                    prompts=[p.model_dump() for p in suggested_prompts] if suggested_prompts else [],
                )

                # Store the assistant response and get its ID
                assistant_msg_id = await store_assistant_response(result.answer)

                # Final chunk with metadata and evidence
                final_chunk = StreamChunk(
                    token="",
                    done=True,
                    conversation_id=conversation_id,
                    entities=entities,
                    confidence=result.confidence,
                    suggested_prompts=suggested_prompts,
                    evidence=evidence_items if evidence_items else None,
                    user_message_id=user_message_id,
                    assistant_message_id=assistant_msg_id,
                )
                yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
                # Trigger async memory extraction (fire-and-forget)
                asyncio.create_task(
                    extract_memories_async(user_id, chat_request.message, llm=llm, graph=graph)
                )
                return

            # General query path - get evidence first
            evidence = await orchestrator.evidence_retriever.retrieve(
                user_id, query_analysis, chat_request.message
            )

            if not evidence:
                # No evidence found - check for user-provided facts first

                # Check for self-facts first (e.g., "I work at Anthropic")
                self_fact = extract_self_fact(chat_request.message)
                if self_fact:
                    field = self_fact["field"]
                    value = self_fact["value"]

                    # Persist to user profile
                    async with get_session_factory()() as session:
                        from backend.db.repositories.user_repository import UserRepository
                        user_repo = UserRepository(session)
                        update_kwargs = {field: value}
                        await user_repo.update_profile(UUID(user_id), **update_kwargs)
                        await session.commit()

                    # Generate acknowledgment response
                    if field == "profession":
                        ack_response = f"Got it! I'll remember that you work at {value}."
                    elif field == "location":
                        ack_response = f"Got it! I'll remember that you're based in {value}."
                    else:
                        ack_response = "Got it! I've updated your profile."

                    for word in ack_response.split():
                        chunk = StreamChunk(token=word + " ", done=False)
                        yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                    assistant_msg_id = await store_assistant_response(ack_response)
                    final_chunk = StreamChunk(
                        token="",
                        done=True,
                        conversation_id=conversation_id,
                        confidence=1.0,
                        user_message_id=user_message_id,
                        assistant_message_id=assistant_msg_id,
                    )
                    yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
                    return

                # Check for relationship facts (e.g., "She is my wife")
                user_fact = extract_user_relationship_fact(
                    chat_request.message,
                    conv_history,
                )

                # If user provided a fact, store it and acknowledge
                if user_fact and user_fact.get("person_name"):
                    person_name = user_fact["person_name"]
                    rel_type = user_fact["relationship_type"]
                    raw_rel = user_fact["raw_relationship"]

                    # Store as answered prompt to prevent re-prompting
                    async with get_session_factory()() as session:
                        from backend.services.prompt_queue import PromptQueueService
                        prompt_queue = PromptQueueService(session)

                        # Create and immediately answer the prompt
                        prompt = await prompt_queue.create_prompt(
                            user_id=UUID(user_id),
                            prompt_type="relationship",
                            question=f"How do you know {person_name}?",
                            entity_name=person_name,
                            entity_type="person",
                        )
                        await prompt_queue.respond_to_prompt(
                            prompt_id=prompt.id,
                            user_id=UUID(user_id),
                            answer=rel_type,
                            custom_input=raw_rel,
                        )

                        # Apply to graph if available
                        logger.info(
                            "Applying relationship to graph",
                            graph_connected=graph.is_connected,
                            person_name=person_name,
                            rel_type=rel_type,
                        )
                        if graph.is_connected:
                            from backend.services.confidence import ConfidenceScoringService
                            conf_service = ConfidenceScoringService(session, graph)
                            entity_id = f"urn:continuum:person:{user_id}:{person_name.lower().replace(' ', '-')}"
                            logger.info(
                                "Calling apply_answer_to_graph",
                                entity_id=entity_id,
                            )
                            result = await conf_service.apply_answer_to_graph(
                                user_id=UUID(user_id),
                                entity_id=entity_id,
                                prompt_type="relationship",
                                answer=rel_type,
                                custom_input=raw_rel,
                            )
                            logger.info(
                                "apply_answer_to_graph result",
                                success=result,
                            )
                        else:
                            logger.warning("Graph not connected, skipping relationship storage")

                        await session.commit()

                    # Generate acknowledgment response
                    ack_response = f"Got it! I'll remember that {person_name} is your {raw_rel}."
                    for word in ack_response.split():
                        chunk = StreamChunk(token=word + " ", done=False)
                        yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                    assistant_msg_id = await store_assistant_response(ack_response)
                    final_chunk = StreamChunk(
                        token="",
                        done=True,
                        conversation_id=conversation_id,
                        confidence=1.0,
                        user_message_id=user_message_id,
                        assistant_message_id=assistant_msg_id,
                    )
                    yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
                    return

                # No fact extracted - use conversational response
                # Format conversation history for context
                history_text = ""
                if conv_history:
                    history_text = "\n\nRecent conversation:\n"
                    for msg in conv_history:
                        role = "User" if msg["role"] == "user" else "Assistant"
                        history_text += f"{role}: {msg['content']}\n"

                # Get current date for context
                today = datetime.now(UTC).strftime("%A, %B %d, %Y")

                conversational_prompt = f"""You are Continuum, a personal AI assistant.

Today's date: {today}

PROVENANCE RULE (ABSOLUTE - NEVER VIOLATE):
This message has NO user data attached. You have ZERO information about the user's:
- Calendar, events, meetings, schedule
- Contacts, people, relationships
- Emails, notes, files
- Any personal facts about their life

For ANY question about personal data: say "I don't have that information stored"
NEVER invent, guess, or fabricate ANY information. Say "I don't know" rather than guess.

STYLE:
- Brief and direct
- No filler phrases
- Use conversation history for context (like "her", "that", "it")
{history_text}
User: {chat_request.message}

Reply honestly. Say "I don't have that information" for personal data questions:"""

                full_response = ""
                async for token in llm.generate_stream(
                    prompt=conversational_prompt,
                    temperature=0.7,
                ):
                    full_response += token
                    chunk = StreamChunk(token=token, done=False)
                    yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                # Final chunk
                assistant_msg_id = await store_assistant_response(full_response)
                final_chunk = StreamChunk(
                    token="",
                    done=True,
                    conversation_id=conversation_id,
                    confidence=0.0,  # No evidence backing this response
                    user_message_id=user_message_id,
                    assistant_message_id=assistant_msg_id,
                )
                yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
                # Trigger async memory extraction (fire-and-forget)
                asyncio.create_task(
                    extract_memories_async(user_id, chat_request.message, llm=llm, graph=graph)
                )
                return

            # Format evidence for prompt
            evidence_text = "\n\n".join(
                [f"[{e['type'].upper()}] {json.dumps(e, default=str)}" for e in evidence]
            )

            # Include user context for personalization (matches non-streaming path)
            context_text = user_context.format_context()
            user_name = user_context.get_name()

            # Format conversation history for context
            history_text = ""
            if conv_history:
                history_text = "\nRecent conversation:\n"
                for msg in conv_history:
                    role = "User" if msg["role"] == "user" else "Assistant"
                    history_text += f"{role}: {msg['content']}\n"
                history_text += "\n"

            # Get current date for context
            today = datetime.now(UTC).strftime("%A, %B %d, %Y")

            prompt = f"""You are answering questions for {user_name}.

Today's date: {today}

{context_text}
{history_text}Evidence from their data:
{evidence_text}

Query: {chat_request.message}

PROVENANCE RULE (ABSOLUTE - NEVER VIOLATE):
You can ONLY state facts that appear in the "Evidence" section above.
- If the evidence doesn't answer the question: say "I don't have that information"
- NEVER invent, guess, or fabricate ANY information (names, dates, places, events, facts)
- It is ALWAYS better to say "I don't know" than to make something up
- Use conversation history for context (like "her", "that", "it")

Respond based ONLY on the evidence. Say "I don't have that information" if evidence is missing:"""

            # Stream response tokens
            full_response = ""
            async for token in llm.generate_stream(
                prompt=prompt,
                system_prompt="You are a helpful personal assistant. ONLY use information from the provided evidence. If the evidence doesn't contain the answer, say you don't have that information. NEVER fabricate data.",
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
            evidence_items: list[EvidenceItem] = []
            for e in evidence:
                # Check if this entity has evidence_content with actual sources
                evidence_content = e.get("evidence_content") or e.get("data", {}).get("evidence_content")
                if evidence_content:
                    # Create evidence items from each source in evidence_content
                    for ec in evidence_content:
                        source_type = ec.get("source_type", "unknown")
                        source_date_str = ec.get("source_date")
                        source_date = datetime.now(UTC)
                        if source_date_str:
                            try:
                                source_date = datetime.strptime(source_date_str, "%Y-%m-%d").replace(tzinfo=UTC)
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
                            source_date=datetime.now(UTC),
                            source_snippet=e.get("content", "") or e.get("name", ""),
                            confidence=e.get("confidence", 0.5),
                            extraction_method="retrieval",
                        )
                    )

            # Check for already answered prompts to avoid re-showing
            answered_names = []
            async with get_session_factory()() as session:
                prompt_repo = PromptRepository(session)
                for entity in entities:
                    entity_name = entity.get("name", "")
                    if entity_name:
                        has_answer = await prompt_repo.has_answered_prompt_for_entity(
                            user_id=UUID(user_id),
                            entity_name=entity_name,
                            prompt_type="relationship",
                        )
                        if has_answer:
                            answered_names.append(entity_name)

            # Generate inline prompts for low-confidence entities (excluding answered)
            suggested_prompts = generate_inline_prompts(
                entities=entities,
                evidence=evidence,
                answered_entity_names=answered_names,
            )

            # Store the assistant response and get its ID
            assistant_msg_id = await store_assistant_response(full_response)

            # Final message with metadata and evidence
            final_chunk = StreamChunk(
                token="",
                done=True,
                conversation_id=conversation_id,
                entities=entities,
                confidence=avg_confidence,
                suggested_prompts=suggested_prompts,
                evidence=evidence_items if evidence_items else None,
                user_message_id=user_message_id,
                assistant_message_id=assistant_msg_id,
            )
            yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"
            # Trigger async memory extraction (fire-and-forget)
            asyncio.create_task(
                extract_memories_async(user_id, chat_request.message, llm=llm, graph=graph)
            )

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
    List all conversations for the current user with preview data.
    """
    from backend.api.v1.schemas.common import PaginationMetadata

    # Get total count
    total = await conversation_repo.count_by_user(current_user.id)

    # Get paginated conversations with preview (message count + last message snippet)
    previews = await conversation_repo.list_by_user_with_preview(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )

    # Build response
    items = [
        ConversationResponse(
            id=p["id"],
            title=p["title"],
            messages=[],  # Don't include messages in list view
            message_count=p["message_count"],
            last_message_snippet=p["last_message_snippet"],
            created_at=p["created_at"],
            updated_at=p["updated_at"],
        )
        for p in previews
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

    # Build message responses with feedback
    messages = [
        MessageResponse(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            evidence_ids=msg.evidence_ids or [],
            entity_ids=msg.entity_ids or [],
            feedback=msg.feedback.rating if msg.feedback else None,
            created_at=msg.created_at,
        )
        for msg in conversation.messages
    ]

    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        messages=messages,
        message_count=len(conversation.messages),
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


# ============================================
# Message Feedback Endpoints
# ============================================


@router.post("/messages/{message_id}/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    message_id: UUID,
    feedback_request: FeedbackRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
    feedback_repo: Annotated[MessageFeedbackRepository, Depends(get_feedback_repository)],
) -> FeedbackResponse:
    """Submit or update feedback on an assistant message."""
    # Verify message exists and belongs to user
    message = await message_repo.get_by_id_for_user(message_id, current_user.id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")

    if message.role != "assistant":
        raise HTTPException(status_code=400, detail="Feedback can only be given on assistant messages")

    feedback = await feedback_repo.upsert(
        message_id=message_id,
        user_id=current_user.id,
        rating=feedback_request.rating,
        comment=feedback_request.comment,
    )
    await db.commit()

    return FeedbackResponse(
        id=feedback.id,
        message_id=feedback.message_id,
        rating=feedback.rating,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )


@router.delete("/messages/{message_id}/feedback")
async def remove_feedback(
    message_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
    feedback_repo: Annotated[MessageFeedbackRepository, Depends(get_feedback_repository)],
) -> DeleteResponse:
    """Remove feedback from a message."""
    # Verify message exists and belongs to user
    message = await message_repo.get_by_id_for_user(message_id, current_user.id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")

    deleted = await feedback_repo.delete_feedback(message_id, current_user.id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Feedback not found")

    await db.commit()
    return DeleteResponse(success=True, message="Feedback removed", deleted_id=message_id)


# ============================================
# Message Management Endpoints
# ============================================


@router.patch("/messages/{message_id}", response_model=MessageResponse)
async def edit_message(
    message_id: UUID,
    update_request: MessageUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
) -> MessageResponse:
    """Edit a user message's content."""
    message = await message_repo.get_by_id_for_user(message_id, current_user.id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")

    if message.role != "user":
        raise HTTPException(status_code=400, detail="Only user messages can be edited")

    updated = await message_repo.update_content(message_id, update_request.content)
    if not updated:
        raise HTTPException(status_code=404, detail="Message not found")
    await db.commit()

    return MessageResponse(
        id=updated.id,
        role=updated.role,
        content=updated.content,
        evidence_ids=updated.evidence_ids or [],
        entity_ids=updated.entity_ids or [],
        created_at=updated.created_at,
    )


@router.delete("/messages/{message_id}")
async def delete_message(
    message_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    message_repo: Annotated[MessageRepository, Depends(get_message_repository)],
) -> DeleteResponse:
    """Delete a message and its paired assistant response (if user message)."""
    message = await message_repo.get_by_id_for_user(message_id, current_user.id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")

    # If deleting a user message, also delete the paired assistant response
    if message.role == "user":
        await message_repo.delete_next_assistant_message(
            conversation_id=message.conversation_id,
            after_created_at=message.created_at,
        )

    await message_repo.delete_message(message_id)
    await db.commit()

    return DeleteResponse(success=True, message="Message deleted", deleted_id=message_id)


# ============================================
# Attachment Endpoints
# ============================================


@router.post("/attachments", response_model=AttachmentResponse)
@limiter.limit(RateLimitConfig.UPLOAD_ENDPOINTS)
async def upload_attachment(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    attachment_repo: Annotated[AttachmentRepository, Depends(get_attachment_repository)],
    file: UploadFile = FastAPIFile(...),
) -> AttachmentResponse:
    """Upload a file attachment for use in chat messages."""
    from backend.services.attachment_service import upload_attachment as do_upload
    from backend.services.attachment_service import validate_attachment

    try:
        validate_attachment(file)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    try:
        result = await do_upload(user_id=current_user.id, file=file)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Store metadata in database
    try:
        attachment = await attachment_repo.create(
            user_id=current_user.id,
            filename=result["filename"],
            mime_type=result["mime_type"],
            size_bytes=result["size_bytes"],
            storage_path=result["storage_path"],
        )
        await db.commit()
    except Exception:
        # Clean up orphaned storage file if DB commit fails
        try:
            from backend.services.attachment_service import _get_supabase_storage
            storage = _get_supabase_storage()
            storage.remove([result["storage_path"]])
        except Exception:
            logger.warning("orphan_cleanup_failed", path=result["storage_path"])
        raise

    return AttachmentResponse(
        id=attachment.id,
        filename=attachment.filename,
        mime_type=attachment.mime_type,
        size_bytes=attachment.size_bytes,
    )
