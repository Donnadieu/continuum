"""Database repositories for data access.

Technical Spec v3 Migration:
    Entity and RawArtifact repositories have been removed.
    Memory data (entities, relationships, evidence) is now stored in
    Supabase Storage via backend/storage/ and indexed in Neo4j.

    Remaining repositories handle Postgres-stored operational data:
    - UserRepository: User accounts (synced with Supabase Auth)
    - DataSourceRepository: OAuth credentials and sync state
    - PromptRepository: Progressive capture prompts
    - ConversationRepository: Chat conversations
    - MessageRepository: Chat messages
"""

from backend.db.repositories.base import BaseRepository
from backend.db.repositories.user_repository import UserRepository
from backend.db.repositories.data_source_repository import DataSourceRepository
from backend.db.repositories.prompts import PromptRepository
from backend.db.repositories.conversation import ConversationRepository
from backend.db.repositories.message import MessageRepository
from backend.db.repositories.message_feedback import MessageFeedbackRepository
from backend.db.repositories.attachment import AttachmentRepository

__all__ = [
    "BaseRepository",
    "UserRepository",
    "DataSourceRepository",
    "PromptRepository",
    "ConversationRepository",
    "MessageRepository",
    "MessageFeedbackRepository",
    "AttachmentRepository",
]
