"""API v1 Pydantic schemas."""

from backend.api.v1.schemas.auth import TokenResponse, UserResponse
from backend.api.v1.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationResponse,
    EvidenceItem,
    MessageResponse,
)
from backend.api.v1.schemas.entities import (
    EntityAliasResponse,
    EntityBrief,
    EntityResponse,
    RelationshipResponse,
)
from backend.api.v1.schemas.evidence import EvidenceLinkResponse

__all__ = [
    # Auth
    "TokenResponse",
    "UserResponse",
    # Chat
    "ChatRequest",
    "ChatResponse",
    "ConversationResponse",
    "MessageResponse",
    "EvidenceItem",
    # Entities
    "EntityResponse",
    "EntityBrief",
    "EntityAliasResponse",
    "RelationshipResponse",
    # Evidence
    "EvidenceLinkResponse",
]
