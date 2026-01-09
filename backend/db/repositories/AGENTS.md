# Repositories Module

Data access layer implementing the repository pattern.

## Quick Reference

- **Primary files**: `base.py`, `entity_repository.py`, `user_repository.py`, `data_source_repository.py`
- **Depends on**: `models/`, `core/` (exceptions)
- **Used by**: `api/v1/`, `services/`
- **Test location**: `tests/test_db/`

## Key Patterns

- All repositories extend `BaseRepository`
- Constructor takes `AsyncSession`
- Methods are async and return model instances or lists
- Always filter by `user_id` for user-scoped queries
- Raise `NotFoundError` when entity doesn't exist

## Entry Points

- `BaseRepository` - Abstract base with common CRUD operations
- `UserRepository` - User account operations
- `EntityRepository` - Entity CRUD with alias support
- `EntityAliasRepository` - Entity alias operations
- `DataSourceRepository` - Data source configuration
- `RawArtifactRepository` - Raw document storage

## Common Tasks

### Use a repository in an endpoint
```python
from backend.db.repositories import EntityRepository

async def get_entities(
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
):
    repo = EntityRepository(session)
    return await repo.get_by_user(user.id)
```

### Create custom repository method
```python
class EntityRepository(BaseRepository[Entity]):
    async def find_by_name(self, user_id: UUID, name: str) -> Entity | None:
        stmt = select(Entity).where(
            Entity.user_id == user_id,
            Entity.canonical_name.ilike(f"%{name}%")
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
```

## Pitfalls

- Never call `session.commit()` in repositories - handled by caller
- Always include `user_id` filter for security (RLS pattern)
- Use `scalar_one_or_none()` for optional single results
- Use `scalars().all()` for lists

## Related

- `../models/AGENTS.md` - ORM model definitions
- `../../api/v1/AGENTS.md` - Uses repositories in endpoints
- `../../core/AGENTS.md` - Exception classes
