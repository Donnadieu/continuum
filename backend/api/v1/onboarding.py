"""Onboarding endpoints."""

import json
from datetime import datetime, timezone
from typing import Annotated, Dict, List, Optional
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.api.v1.schemas.onboarding import (
    ExtractedProfileData,
    OnboardingChatRequest,
    OnboardingChatResponse,
    OnboardingChatStartResponse,
    OnboardingCompleteResponse,
    OnboardingStatusResponse,
)
from backend.db.models.conversation import Conversation, Message
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.middleware.rate_limit import limiter, RateLimitConfig
from backend.agents.llm_provider import get_llm_provider

logger = structlog.get_logger()
router = APIRouter()

# Onboarding chat question configuration
ONBOARDING_QUESTIONS = [
    {
        "key": "name",
        "question": "What should I call you?",
        "field": "display_name",
    },
    {
        "key": "profession",
        "question": "What do you do for work? (e.g., Software Engineer, Designer, Product Manager)",
        "field": "profession",
    },
    {
        "key": "location",
        "question": "Where are you based?",
        "field": "location",
    },
    {
        "key": "about",
        "question": "Tell me a bit about yourself - what are your interests or what would you like me to know about you?",
        "field": "about",
    },
]

ONBOARDING_GREETING = """Hi! I'm excited to help you get the most out of Continuum. Let me learn a bit about you so I can personalize your experience.

What should I call you?"""

EXTRACTION_SYSTEM_PROMPT = """You are a helpful assistant that extracts structured profile information from user responses during an onboarding conversation.

Given the current question being asked and the user's response, extract the relevant information.

Current question key: {question_key}
Field to extract: {field_name}

Respond with a JSON object containing only the extracted field. If the user's response doesn't contain relevant information, return an empty JSON object {{}}.

Examples:
- For "name" question with response "Call me John": {{"display_name": "John"}}
- For "profession" question with response "I'm a software engineer at Google": {{"profession": "Software Engineer"}}
- For "location" question with response "I live in San Francisco, CA": {{"location": "San Francisco, CA"}}
- For "about" question with response "I love hiking and building side projects": {{"about": "Loves hiking and building side projects"}}

Only output valid JSON. Do not include explanations."""

TRANSITION_PROMPT = """You are a friendly onboarding assistant for Continuum, an AI-powered personal context platform.

The user just answered a question about their {field_name}. Their response was: "{user_response}"

Generate a brief, warm acknowledgment (1 sentence) and then ask the next question: "{next_question}"

Keep your response conversational and friendly. Don't repeat information unnecessarily."""

COMPLETION_PROMPT = """You are a friendly onboarding assistant for Continuum, an AI-powered personal context platform.

The user just completed the onboarding chat. Their profile information:
- Name: {display_name}
- Profession: {profession}
- Location: {location}
- About: {about}

Generate a brief, warm completion message (2-3 sentences) thanking them and letting them know their Continuum is ready to use. Personalize the message based on their profile if possible."""


@router.get("/status", response_model=OnboardingStatusResponse)
async def get_onboarding_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingStatusResponse:
    """
    Get the current user's onboarding status.

    Returns whether onboarding is completed and list of connected sources.
    """
    from backend.db.repositories import DataSourceRepository, UserRepository

    data_source_repo = DataSourceRepository(db)
    user_repo = UserRepository(db)

    # Get connected data sources
    sources = await data_source_repo.get_all_for_user(current_user.id)
    connected_sources = [source.source_type for source in sources]

    return OnboardingStatusResponse(
        onboarding_completed=await user_repo.is_onboarding_complete(current_user),
        completed_at=current_user.onboarding_completed_at,
        connected_sources=connected_sources,
    )


@router.post("/completions", response_model=OnboardingCompleteResponse)
async def complete_onboarding(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingCompleteResponse:
    """
    Create an onboarding completion record to mark onboarding as complete.

    Requires at least one data source to be connected.
    """
    from backend.db.repositories import DataSourceRepository, UserRepository

    data_source_repo = DataSourceRepository(db)
    user_repo = UserRepository(db)

    # Check if user has at least one data source
    has_source = await data_source_repo.has_any_source(current_user.id)

    if not has_source:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one data source must be connected before completing onboarding",
        )

    # Mark onboarding as complete
    updated_user = await user_repo.mark_onboarding_complete(current_user)
    now = updated_user.onboarding_completed_at
    await db.commit()

    logger.info(
        "User completed onboarding",
        user_id=str(current_user.id),
        completed_at=now.isoformat(),
    )

    return OnboardingCompleteResponse(
        success=True,
        completed_at=now,
    )


# ============================================================================
# Onboarding Chat Endpoints
# ============================================================================


def _get_question_index_from_conversation(messages: List[Message]) -> int:
    """
    Determine which question we're on based on conversation history.
    Count user messages to figure out how many questions have been answered.
    """
    user_message_count = sum(1 for msg in messages if msg.role == "user")
    return user_message_count


def _calculate_progress(question_index: int) -> int:
    """Calculate progress percentage based on question index."""
    total_questions = len(ONBOARDING_QUESTIONS)
    if question_index >= total_questions:
        return 100
    return int((question_index / total_questions) * 100)


async def _extract_profile_data(
    llm, user_message: str, question_key: str, field_name: str
) -> Dict:
    """Use LLM to extract structured data from user's response."""
    try:
        prompt = f'User response: "{user_message}"'
        system = EXTRACTION_SYSTEM_PROMPT.format(
            question_key=question_key, field_name=field_name
        )

        response = await llm.generate(
            prompt=prompt,
            system_prompt=system,
            temperature=0.1,
            max_tokens=200,
        )

        # Parse JSON from response
        # Try to find JSON in the response
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()

        return json.loads(response)
    except (json.JSONDecodeError, Exception) as e:
        logger.warning(
            "Failed to extract profile data",
            error=str(e),
            question_key=question_key,
            response=user_message[:100],
        )
        # Return the raw response as the field value as fallback
        return {field_name: user_message}


async def _generate_transition_message(
    llm, field_name: str, user_response: str, next_question: str
) -> str:
    """Generate a natural transition to the next question."""
    try:
        prompt = TRANSITION_PROMPT.format(
            field_name=field_name,
            user_response=user_response,
            next_question=next_question,
        )

        response = await llm.generate(
            prompt=prompt,
            system_prompt="You are a friendly onboarding assistant.",
            temperature=0.7,
            max_tokens=200,
        )
        return response.strip()
    except Exception as e:
        logger.warning("Failed to generate transition message", error=str(e))
        # Fallback to simple message
        return f"Great! {next_question}"


async def _generate_completion_message(
    llm,
    display_name: Optional[str],
    profession: Optional[str],
    location: Optional[str],
    about: Optional[str],
) -> str:
    """Generate a personalized completion message."""
    try:
        prompt = COMPLETION_PROMPT.format(
            display_name=display_name or "there",
            profession=profession or "not specified",
            location=location or "not specified",
            about=about or "not specified",
        )

        response = await llm.generate(
            prompt=prompt,
            system_prompt="You are a friendly onboarding assistant.",
            temperature=0.7,
            max_tokens=200,
        )
        return response.strip()
    except Exception as e:
        logger.warning("Failed to generate completion message", error=str(e))
        # Fallback message
        name = display_name or "there"
        return f"Welcome aboard, {name}! Your Continuum is all set up and ready to help you. You can start exploring your personalized AI assistant now."


@router.get("/chat/start", response_model=OnboardingChatStartResponse)
@limiter.limit(RateLimitConfig.AUTHENTICATED_DEFAULT)
async def start_onboarding_chat(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingChatStartResponse:
    """
    Start a new onboarding chat conversation.

    Returns the greeting message and first question.
    If an existing onboarding conversation exists, resumes it.
    """
    # Check if there's an existing onboarding conversation
    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.user_id == current_user.id)
        .where(Conversation.conversation_type == "onboarding")
        .order_by(Conversation.created_at.desc())
        .limit(1)
    )
    existing_conversation = result.scalar_one_or_none()

    if existing_conversation:
        # Resume existing conversation
        question_index = _get_question_index_from_conversation(
            existing_conversation.messages
        )
        progress = _calculate_progress(question_index)
        is_complete = question_index >= len(ONBOARDING_QUESTIONS)

        if is_complete:
            # Already completed
            return OnboardingChatStartResponse(
                message="You've already completed the onboarding chat!",
                conversation_id=existing_conversation.id,
                is_complete=True,
                progress=100,
                next_question_key=None,
            )

        # Get last assistant message
        assistant_messages = [
            m for m in existing_conversation.messages if m.role == "assistant"
        ]
        last_message = (
            assistant_messages[-1].content if assistant_messages else ONBOARDING_GREETING
        )

        return OnboardingChatStartResponse(
            message=last_message,
            conversation_id=existing_conversation.id,
            is_complete=False,
            progress=progress,
            next_question_key=ONBOARDING_QUESTIONS[question_index]["key"],
        )

    # Create new onboarding conversation
    conversation = Conversation(
        id=uuid4(),
        user_id=current_user.id,
        title="Onboarding Chat",
        conversation_type="onboarding",
    )
    db.add(conversation)
    await db.flush()

    # Store the greeting as the first assistant message
    greeting_message = Message(
        id=uuid4(),
        conversation_id=conversation.id,
        role="assistant",
        content=ONBOARDING_GREETING,
    )
    db.add(greeting_message)
    await db.commit()

    logger.info(
        "Started onboarding chat",
        user_id=str(current_user.id),
        conversation_id=str(conversation.id),
    )

    return OnboardingChatStartResponse(
        message=ONBOARDING_GREETING,
        conversation_id=conversation.id,
        is_complete=False,
        progress=0,
        next_question_key=ONBOARDING_QUESTIONS[0]["key"],
    )


@router.post("/chat", response_model=OnboardingChatResponse)
@limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)
async def send_onboarding_chat_message(
    request: Request,
    chat_request: OnboardingChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingChatResponse:
    """
    Send a message in the onboarding chat and get the next question.

    Uses LLM to extract structured data from user's free-form responses
    and saves to user profile fields.
    """
    # Get the conversation
    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == chat_request.conversation_id)
        .where(Conversation.user_id == current_user.id)
        .where(Conversation.conversation_type == "onboarding")
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Onboarding conversation not found",
        )

    # Determine current question index
    question_index = _get_question_index_from_conversation(conversation.messages)

    if question_index >= len(ONBOARDING_QUESTIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Onboarding chat already completed",
        )

    current_question = ONBOARDING_QUESTIONS[question_index]

    # Store user message
    user_message = Message(
        id=uuid4(),
        conversation_id=conversation.id,
        role="user",
        content=chat_request.message,
    )
    db.add(user_message)
    await db.flush()

    # Extract structured data using LLM
    llm = get_llm_provider()
    extracted = await _extract_profile_data(
        llm,
        chat_request.message,
        current_question["key"],
        current_question["field"],
    )

    # Update user profile with extracted data
    if extracted:
        field_name = current_question["field"]
        if field_name in extracted and extracted[field_name]:
            setattr(current_user, field_name, extracted[field_name])
            await db.flush()

    # Move to next question
    next_question_index = question_index + 1
    progress = _calculate_progress(next_question_index)
    is_complete = next_question_index >= len(ONBOARDING_QUESTIONS)

    if is_complete:
        # Generate completion message
        assistant_response = await _generate_completion_message(
            llm,
            current_user.display_name,
            current_user.profession,
            current_user.location,
            current_user.about,
        )
        next_question_key = None

        # Mark onboarding chat as complete
        current_user.onboarding_chat_completed_at = datetime.now(timezone.utc)
        await db.flush()

        logger.info(
            "Completed onboarding chat",
            user_id=str(current_user.id),
            conversation_id=str(conversation.id),
        )
    else:
        # Generate transition message to next question
        next_question = ONBOARDING_QUESTIONS[next_question_index]
        assistant_response = await _generate_transition_message(
            llm,
            current_question["field"],
            chat_request.message,
            next_question["question"],
        )
        next_question_key = next_question["key"]

    # Store assistant response
    assistant_message = Message(
        id=uuid4(),
        conversation_id=conversation.id,
        role="assistant",
        content=assistant_response,
    )
    db.add(assistant_message)

    # Update conversation timestamp
    conversation.updated_at = datetime.now(timezone.utc)

    await db.commit()

    # Build extracted data for response
    extracted_data = ExtractedProfileData(
        display_name=current_user.display_name,
        profession=current_user.profession,
        location=current_user.location,
        about=current_user.about,
    )

    return OnboardingChatResponse(
        message=assistant_response,
        conversation_id=conversation.id,
        is_complete=is_complete,
        progress=progress,
        next_question_key=next_question_key,
        extracted_data=extracted_data,
    )
