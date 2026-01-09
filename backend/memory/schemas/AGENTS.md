# Memory Schemas

JSON-LD canonical record definitions for cognitive memory layers.

## Quick Reference

- **Primary files**: `base.py`, `claim.py`, `evidence.py`, `episode.py`
- **Depends on**: Pydantic
- **Used by**: `extractors/`, `storage/`, `graph/`, `api/v1/`
- **Test location**: `tests/test_memory/test_schemas.py`

## Key Patterns

- All schemas inherit from `CanonicalRecord`
- Use `Field(alias='@type')` for JSON-LD fields
- `model_config = ConfigDict(populate_by_name=True)` for alias support
- Use `@field_serializer` for custom datetime serialization
- Confidence scores are 0.0-1.0 floats

## Entry Points

**Base Types:**
- `CanonicalRecord` - Base class with @context, @type, @id
- `RefLink` - Reference to another record
- `EvidenceRefLink` - Typed reference with @type

**Memory Layers:**
- `EvidenceRecord` - Source evidence backing claims
- `ClaimRecord` - Factual claims with verification status
- `EpisodeRecord` - Events and experiences
- `PreferenceRecord`, `CoreValueRecord` - User preferences
- `SemanticKnowledgeRecord` - Domain knowledge
- `ReasoningPatternRecord` - Thinking patterns
- `DecisionRecord` - Decision history

## Common Tasks

### Define a new record type
```python
from backend.memory.schemas.base import CanonicalRecord
from pydantic import Field

class MyRecord(CanonicalRecord):
    type_name: str = Field(alias='@type', default='MyRecord')
    my_field: str = Field(description="Custom field")
```

### Serialize to JSON-LD
```python
record = ClaimRecord(...)
json_ld = record.model_dump(by_alias=True)
# {"@context": "...", "@type": "ClaimRecord", "@id": "urn:..."}
```

## Pitfalls

- Always use `by_alias=True` when serializing for JSON-LD output
- Don't use `class Config:` - use `model_config = ConfigDict(...)` instead
- `user_id` must be string (for JSON storage), not UUID

## Related

- `../AGENTS.md` - Memory module overview
- `../../storage/AGENTS.md` - Persistence layer
- `README.md` - Detailed schema documentation
