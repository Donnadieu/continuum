# Database Module

SQLAlchemy async ORM layer with PostgreSQL backend.

## Quick Reference

- **Primary files**: `session.py`, `models/`, `repositories/`
- **Depends on**: `core/` (exceptions, enums)
- **Used by**: `api/v1/`, `services/`, `extractors/`
- **Test location**: `tests/test_db/`

## Key Patterns

- All database operations are async (`async/await`)
- Use `AsyncSession` from dependency injection
- Repository pattern for data access (don't query models directly in endpoints)
- User isolation via `user_id` field on all user-scoped models

## Entry Points

- `session.get_db_session()` - Async generator for FastAPI dependency
- `models.*` - SQLAlchemy ORM models
- `repositories.*` - Data access layer classes

## Common Tasks

### Get a database session in an endpoint
```python
from backend.db.session import get_db_session
from sqlalchemy.ext.asyncio import AsyncSession

async def endpoint(session: AsyncSession = Depends(get_db_session)):
    # Use session for queries
```

### Use a repository
```python
from backend.db.repositories import EntityRepository

repo = EntityRepository(session)
entities = await repo.get_by_user(user_id)
```

## Pitfalls

- Always use `await` with session operations
- Never commit in repositories - let the session handler manage transactions
- Always filter by `user_id` for user-scoped data (RLS enforcement)

## Related

- `models/AGENTS.md` - ORM model definitions
- `repositories/AGENTS.md` - Data access patterns
- `../api/v1/AGENTS.md` - Uses sessions via dependency injection
