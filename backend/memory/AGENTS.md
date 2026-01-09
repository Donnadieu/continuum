# Memory Module

Cognitive memory layer with JSON-LD canonical record schemas.

## Quick Reference

- **Primary files**: `schemas/` (all record types)
- **Depends on**: None (foundation module)
- **Used by**: `extractors/`, `storage/`, `graph/`, `api/v1/`
- **Test location**: `tests/test_memory/`

## Key Patterns

- All records inherit from `CanonicalRecord` (Pydantic models, not SQLAlchemy)
- Records use JSON-LD structure with `@context`, `@type`, `@id` fields
- URN identifiers: `urn:continuum:{type}:{user_id}:{record_id}`
- User isolation via `user_id` field
- Stored as JSON files in object storage, not PostgreSQL

## Entry Points

- `create_urn()` - Generate URN identifiers
- `extract_id_from_urn()` - Parse URN components
- `CanonicalRecord` - Base class for all memory records
- `RefLink` - Reference links between records
- `EvidenceRecord`, `ClaimRecord` - Core provenance types

## Common Tasks

### Create a canonical record
```python
from backend.memory import ClaimRecord, create_urn

claim = ClaimRecord(
    id=create_urn("claim", user_id),
    user_id=str(user_id),
    claim_text="John works at Acme Corp",
    confidence=0.9,
)
```

### Reference another record
```python
from backend.memory import RefLink

ref = RefLink(id="urn:continuum:evidence:user123:abc456")
claim.evidence_refs.append(ref)
```

## Pitfalls

- These are Pydantic models, NOT SQLAlchemy - don't add to DB sessions
- Always use `create_urn()` for IDs, never raw strings
- Store via `storage/` module, not directly

## Related

- `schemas/AGENTS.md` - Detailed schema definitions
- `../storage/AGENTS.md` - Where records are persisted
- `../graph/AGENTS.md` - Where records are indexed for search
