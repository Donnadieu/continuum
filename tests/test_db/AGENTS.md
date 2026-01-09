# Database Tests

Tests for SQLAlchemy models and database operations.

## Quick Reference

- **Primary files**: `test_models.py`
- **Tests**: `backend/db/models/`, `backend/db/repositories/`
- **Fixtures needed**: `db_session`, `test_user`

## Key Patterns

- Use `db_session` fixture for all database tests
- Each test gets fresh tables (drop + create)
- Always `await session.commit()` after adds
- Use `session.refresh(obj)` to get generated values
- Test unique constraints with `pytest.raises`

## Common Tasks

### Test model creation
```python
from backend.db.models import Entity

@pytest.mark.asyncio
async def test_create_entity(db_session, test_user):
    entity = Entity(
        id=uuid4(),
        user_id=test_user.id,
        entity_type="person",
        canonical_name="Test Person",
        confidence_score=0.9,
    )
    db_session.add(entity)
    await db_session.commit()
    await db_session.refresh(entity)

    assert entity.id is not None
    assert entity.created_at is not None
```

### Test unique constraint
```python
@pytest.mark.asyncio
async def test_email_unique(db_session):
    user1 = User(id=uuid4(), email="test@example.com")
    db_session.add(user1)
    await db_session.commit()

    user2 = User(id=uuid4(), email="test@example.com")
    db_session.add(user2)

    with pytest.raises(Exception):  # IntegrityError
        await db_session.commit()
```

### Test repository
```python
from backend.db.repositories import EntityRepository

@pytest.mark.asyncio
async def test_repository_query(db_session, test_user):
    # Setup: create test entity
    entity = Entity(user_id=test_user.id, ...)
    db_session.add(entity)
    await db_session.commit()

    # Test repository
    repo = EntityRepository(db_session)
    entities = await repo.get_by_user(test_user.id)
    assert len(entities) == 1
```

## Pitfalls

- Always use `await` for session operations
- `test_user` fixture already commits - don't double commit
- Foreign key constraints require parent objects to exist first
- Session is rolled back after each test automatically

## Related

- `../AGENTS.md` - Test fixtures overview
- `../../backend/db/models/AGENTS.md` - Model definitions
- `../../backend/db/repositories/AGENTS.md` - Repository patterns
