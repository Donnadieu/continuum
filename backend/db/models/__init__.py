"""Database models.

Note: Cognitive memory schemas (Preference, Decision, Narrative, Semantic, Reasoning)
have been moved to backend/memory/schemas/ as Pydantic models with JSON-LD support.
These SQLAlchemy models remain for PostgreSQL-backed features (sessions, sync metadata).
"""

from backend.db.models.base import Base
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
from backend.db.models.raw_artifact import RawArtifact
from backend.db.models.entity import Entity, EntityAlias
from backend.db.models.relationship import Relationship
from backend.db.models.event import Event
from backend.db.models.embedding import Embedding
from backend.db.models.conversation import Conversation, Message
from backend.db.models.user_prompt import UserPrompt

__all__ = [
    "Base",
    "User",
    "DataSource",
    "RawArtifact",
    "Entity",
    "EntityAlias",
    "Relationship",
    "Event",
    "Embedding",
    "Conversation",
    "Message",
    "UserPrompt",
]
