# Core Module

Business logic foundations: confidence scoring, provenance tracking, enums, and exceptions.

## Quick Reference

- **Primary files**: `confidence.py`, `provenance.py`, `enums.py`, `exceptions.py`
- **Depends on**: None (foundation module)
- **Used by**: All backend modules
- **Test location**: `tests/test_core/`

## Key Patterns

- All exceptions inherit from `ContinuumError`
- Use `DataSourceType` enum for source type consistency
- Use `SyncStatus` enum for sync state tracking
- Confidence scores are always 0.0-1.0 floats
- Provenance chains must be traceable to raw artifacts

## Entry Points

- `confidence.calculate_confidence()` - Compute aggregate confidence scores
- `provenance.validate_evidence_chain()` - Verify provenance integrity
- `enums.DataSourceType` - Enum: GOOGLE_GMAIL, GOOGLE_CALENDAR, GOOGLE_CONTACTS, LINKEDIN, MANUAL
- `enums.SyncStatus` - Enum: PENDING, SYNCING, COMPLETED, ERROR
- `exceptions.*Error` - Custom exception hierarchy

## Common Tasks

### Raise a domain exception
```python
from backend.core import NotFoundError, ValidationError

raise NotFoundError(f"Entity {entity_id} not found")
raise ValidationError("Invalid confidence score")
```

### Check data source type
```python
from backend.core.enums import DataSourceType

if source.source_type == DataSourceType.GOOGLE_GMAIL:
    # Handle Gmail-specific logic
```

## Pitfalls

- Never use generic `Exception` - always use `ContinuumError` subclasses
- Confidence scores outside 0.0-1.0 will fail validation
- `DataSourceType` values are lowercase strings (e.g., "google_gmail")

## Related

- `../db/AGENTS.md` - Uses exceptions for DB errors
- `../memory/schemas/AGENTS.md` - Uses confidence scoring patterns
