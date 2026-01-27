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
from backend.db.repositories.prompts import PromptRepository
from backend.db.session import get_db_session, get_session_factory
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.middleware.rate_limit import limiter, RateLimitConfig
from backend.query.retriever import RetrievalOrchestrator, UserContext, is_self_referential_query
from backend.agents.llm_provider import get_llm_provider
from backend.services.inline_prompts import generate_inline_prompts
from backend.services.user_fact_extractor import extract_user_relationship_fact, extract_self_fact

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

    # Get conversation history for multi-turn context (before adding new message)
    conversation_history = []
    if chat_request.conversation_id:
        conv_with_msgs = await conversation_repo.get_with_messages(
            conversation_id=conversation.id,
            user_id=current_user.id,
        )
        if conv_with_msgs and conv_with_msgs.messages:
            # Get last N messages for context (avoid token limits)
            recent_messages = conv_with_msgs.messages[-10:]  # Last 10 messages
            conversation_history = [
                {"role": msg.role, "content": msg.content}
                for msg in recent_messages
            ]

    # Store user message
    await message_repo.create_user_message(
        conversation_id=conversation.id,
        content=chat_request.message,
    )
    await db.commit()

    # Capture values for use in the generator (closures)
    conversation_id = conversation.id
    conv_history = conversation_history  # Closure capture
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

                # Build entities from citations (which have name and confidence)
                # Also extract entity from query for "who is X" queries
                entities = []
                seen_names = set()

                # For "who is X" and "how do i know X" queries, add the person as an entity
                # Use confidence from citations or default to 0.5 (triggers prompt)
                if message_lower.startswith("who is"):
                    query_person = message_stripped[6:].strip().rstrip("?")
                    if query_person and query_person.lower() not in seen_names:
                        # Get average confidence from citations for this person
                        person_confidence = 0.5  # Default - triggers prompt
                        for citation in result.citations:
                            if citation.confidence:
                                person_confidence = min(person_confidence, citation.confidence)
                        entities.append({
                            "name": query_person,
                            "type": "person",
                            "confidence": person_confidence,
                        })
                        seen_names.add(query_person.lower())
                elif message_lower.startswith("how do i know"):
                    query_person = message_stripped[13:].strip().rstrip("?")
                    if query_person and query_person.lower() not in seen_names:
                        person_confidence = 0.5
                        for citation in result.citations:
                            if citation.confidence:
                                person_confidence = min(person_confidence, citation.confidence)
                        entities.append({
                            "name": query_person,
                            "type": "person",
                            "confidence": person_confidence,
                        })
                        seen_names.add(query_person.lower())

                # Also check entities_mentioned (handles both dict and string formats)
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
                    evidence=[],
                    answered_entity_names=answered_names,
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
                        ack_response = f"Got it! I've updated your profile."

                    for word in ack_response.split():
                        chunk = StreamChunk(token=word + " ", done=False)
                        yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                    final_chunk = StreamChunk(
                        token="",
                        done=True,
                        conversation_id=conversation_id,
                        confidence=1.0,
                    )
                    yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"

                    # Store the response
                    async with get_session_factory()() as session:
                        msg_repo = MessageRepository(session)
                        await msg_repo.create_assistant_message(
                            conversation_id=conversation_id,
                            content=ack_response,
                        )
                        await session.commit()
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
                        if graph.is_connected:
                            from backend.services.confidence import ConfidenceScoringService
                            conf_service = ConfidenceScoringService(session, graph)
                            await conf_service.apply_answer_to_graph(
                                user_id=UUID(user_id),
                                entity_id=f"urn:continuum:person:{user_id}:{person_name.lower().replace(' ', '-')}",
                                prompt_type="relationship",
                                answer=rel_type,
                                custom_input=raw_rel,
                            )

                        await session.commit()

                    # Generate acknowledgment response
                    ack_response = f"Got it! I'll remember that {person_name} is your {raw_rel}."
                    for word in ack_response.split():
                        chunk = StreamChunk(token=word + " ", done=False)
                        yield json.dumps(chunk.model_dump(mode="json")) + "\n"

                    final_chunk = StreamChunk(
                        token="",
                        done=True,
                        conversation_id=conversation_id,
                        confidence=1.0,
                    )
                    yield json.dumps(final_chunk.model_dump(mode="json")) + "\n"

                    # Store the response
                    async with get_session_factory()() as session:
                        msg_repo = MessageRepository(session)
                        await msg_repo.create_assistant_message(
                            conversation_id=conversation_id,
                            content=ack_response,
                        )
                        await session.commit()
                    return

                # No fact extracted - use conversational response
                # Format conversation history for context
                history_text = ""
                if conv_history:
                    history_text = "\n\nRecent conversation:\n"
                    for msg in conv_history:
                        role = "User" if msg["role"] == "user" else "Assistant"
                        history_text += f"{role}: {msg['content']}\n"

                conversational_prompt = f"""You are Continuum, a personal AI assistant.

STYLE:
- Brief and direct - match the length and energy of the user's message
- Natural variety - don't start every response the same way
- No filler phrases like "Great to hear from you" or "That's a great question"
- No emojis unless the user uses them first
- Skip greetings if already in conversation flow

RESPOND NATURALLY:
- Short messages get short replies
- Questions get direct answers
- Casual chat stays casual
- If you can help with their emails, calendar, or notes, mention it naturally when relevant
- When user refers to something from the conversation (like "her", "that", "it"), use the conversation history to understand context
{history_text}
User: {chat_request.message}

Reply naturally:"""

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

            # Format conversation history for context
            history_text = ""
            if conv_history:
                history_text = "\nRecent conversation:\n"
                for msg in conv_history:
                    role = "User" if msg["role"] == "user" else "Assistant"
                    history_text += f"{role}: {msg['content']}\n"
                history_text += "\n"

            prompt = f"""You are answering questions for {user_name} based on their personal knowledge base.

{context_text}
{history_text}Evidence from their data:
{evidence_text}

Query: {chat_request.message}

When the user refers to something from the conversation (like "her", "that", "it", "more"), use the conversation history to understand context.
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
