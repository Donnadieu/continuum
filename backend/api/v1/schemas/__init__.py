"""API v1 Pydantic schemas."""

from backend.api.v1.schemas.auth import TokenResponse, UserResponse
from backend.api.v1.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationResponse,
    EvidenceItem,
    MessageResponse,
)
from backend.api.v1.schemas.common import (
    DeleteResponse,
    ErrorResponse,
    PaginationMetadata,
    SuccessResponse,
)
from backend.api.v1.schemas.entities import (
    EntityAliasResponse,
    EntityBrief,
    EntityListResponse,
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
    # Common
    "DeleteResponse",
    "ErrorResponse",
    "PaginationMetadata",
    "SuccessResponse",
    # Entities
    "EntityResponse",
    "EntityBrief",
    "EntityListResponse",
    "EntityAliasResponse",
    "RelationshipResponse",
    # Evidence
    "EvidenceLinkResponse",
]
