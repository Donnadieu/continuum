# Database Models

SQLAlchemy ORM models for PostgreSQL-backed entities.

## Quick Reference

- **Primary files**: `user.py`, `entity.py`, `relationship.py`, `data_source.py`, `raw_artifact.py`
- **Depends on**: `base.py` (Base, mixins)
- **Used by**: `repositories/`, `api/v1/`, `services/`
- **Test location**: `tests/test_db/test_models.py`

## Key Patterns

- All models inherit from `Base` (DeclarativeBase)
- Use `UUIDMixin` for UUID primary keys
- Use `TimestampMixin` for created_at/updated_at
- User-scoped models have `user_id` foreign key
- Relationships use `relationship()` with `back_populates`

## Entry Points

- `User` - User accounts (synced with Supabase Auth)
- `Entity` - People, places, organizations, concepts
- `EntityAlias` - Alternative names/identifiers for entities
- `Relationship` - Connections between entities
- `DataSource` - Integration configurations (Gmail, Calendar, etc.)
- `RawArtifact` - Original source documents
- `Embedding` - Vector embeddings for similarity search
- `Conversation`, `Message` - Chat history

## Common Tasks

### Create a new model instance
```python
from backend.db.models import Entity
from uuid import uuid4

entity = Entity(
    id=uuid4(),
    user_id=user.id,
    entity_type="person",
    canonical_name="John Doe",
    confidence_score=0.9,
)
session.add(entity)
await session.commit()
```

### Query with relationships
```python
from sqlalchemy.orm import selectinload

stmt = select(Entity).options(
    selectinload(Entity.aliases)
).where(Entity.user_id == user_id)
```

## Pitfalls

- Always provide `user_id` for user-scoped models
- Use `uuid4()` for new IDs - don't let DB generate them
- Cognitive memory models (Preference, Decision, etc.) are in `memory/schemas/`, not here
- `confidence_score` must be between 0.0 and 1.0

## Related

- `../AGENTS.md` - Database session management
- `../repositories/AGENTS.md` - Data access layer
- `../../memory/schemas/AGENTS.md` - Cognitive memory Pydantic models
