"""Database models.

Note: Cognitive memory schemas (Preference, Decision, Narrative, Semantic, Reasoning)
have been moved to backend/memory/schemas/ as Pydantic models with JSON-LD support.
Entity, Relationship, Event, RawArtifact, and Embedding models have been removed as part
of the Technical Spec v3 migration - this data is now stored in Supabase Storage.
These SQLAlchemy models remain for PostgreSQL-backed features (sessions, sync metadata).
"""

from backend.db.models.base import Base
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
from backend.db.models.conversation import Conversation, Message
from backend.db.models.user_prompt import UserPrompt
from backend.db.models.message_feedback import MessageFeedback
from backend.db.models.chat_attachment import ChatAttachment

__all__ = [
    "Base",
    "User",
    "DataSource",
    "Conversation",
    "Message",
    "UserPrompt",
    "MessageFeedback",
    "ChatAttachment",
]
