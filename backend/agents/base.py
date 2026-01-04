"""Base agent class and common types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Generic, List, Optional, TypeVar
from uuid import UUID

import structlog
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger()

InputType = TypeVar("InputType")
OutputType = TypeVar("OutputType")


@dataclass
class AgentContext:
    """Context shared across agent operations."""

    user_id: UUID
    trace_id: str  # For logging/debugging
    evidence_chain: List[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


@dataclass
class AgentResult(Generic[OutputType]):
    """Standardized result from any agent."""

    success: bool
    data: Optional[OutputType] = None
    evidence_added: List[dict] = field(default_factory=list)
    confidence: float = 1.0
    errors: List[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class BaseAgent(ABC, Generic[InputType, OutputType]):
    """
    Base class for all AI agents in Continuum.

    Each agent:
    - Has access to the LLM and database
    - Operates on specific input types
    - Produces specific output types
    - Must create evidence for any claims made
    """

    def __init__(
        self,
        llm_client: AsyncOpenAI,
        db_session: AsyncSession,
        model: str = "gpt-4-turbo-preview",
    ):
        self.llm = llm_client
        self.db = db_session
        self.model = model
        self.logger = logger.bind(agent=self.__class__.__name__)

    @abstractmethod
    async def execute(
        self,
        context: AgentContext,
        input_data: InputType,
    ) -> AgentResult[OutputType]:
        """
        Execute the agent's primary function.

        Args:
            context: Shared context for this operation
            input_data: The input to process

        Returns:
            AgentResult with the processed output
        """
        pass

    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """
        Make an LLM call with standard error handling.

        Returns the assistant's response content.
        """
        try:
            response = await self.llm.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            self.logger.error("LLM call failed", error=str(e))
            raise

    async def call_llm_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
    ) -> dict:
        """
        Make an LLM call expecting JSON output.

        Uses response_format for guaranteed JSON.
        """
        import json

        try:
            response = await self.llm.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
            return json.loads(content)
        except json.JSONDecodeError as e:
            self.logger.error("Failed to parse LLM JSON response", error=str(e))
            return {}
        except Exception as e:
            self.logger.error("LLM JSON call failed", error=str(e))
            raise
