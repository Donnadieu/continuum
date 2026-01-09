# Extractors Module

LLM-powered entity extraction from raw artifacts to canonical records.

## Quick Reference

- **Primary files**: `person.py`, `relationship.py`, `event.py`, `fact.py`
- **Depends on**: `agents/`, `storage/`, `graph/`, `memory/schemas/`
- **Used by**: `services/sync/`, `api/v1/`
- **Test location**: `tests/extractors/`

## Key Patterns

- Each extractor accepts optional `llm_provider`, `storage_service`, `graph_service`
- Lazy initialization via `@property` with `_llm`, `_storage`, `_graph`
- Extraction prompts are module-level constants (e.g., `PERSON_EXTRACTION_PROMPT`)
- All extractors are async and return lists of canonical records
- Always create records with proper URNs via `create_urn()`

## Entry Points

- `PersonExtractor` - Extract Person entities from contacts, emails
- `RelationshipExtractor` - Extract relationships (knows, works_with, etc.)
- `EventExtractor` - Extract Episode records from calendar/email
- `FactExtractor` - Extract semantic knowledge facts

## Common Tasks

### Extract persons from contacts data
```python
from backend.extractors import PersonExtractor

extractor = PersonExtractor()
persons = await extractor.extract(user_id, contacts_data)
```

### Extract with custom services (for testing)
```python
extractor = EventExtractor(
    llm_provider=mock_llm,
    storage_service=mock_storage,
    graph_service=mock_graph,
)
```

### Process raw sync data
```python
# Extractors read from storage paths like:
# users/{user_id}/raw/google_gmail/{artifact_id}.json
episodes = await extractor.extract_from_gmail(user_id, gmail_data)
```

## Pitfalls

- `MAX_CONTENT_LENGTH` (8000) limits LLM input - content is truncated
- Always wrap LLM JSON parsing in try/except for malformed responses
- Test with mock LLM providers - real API calls are slow and costly
- Each extractor creates both records AND indexes them in graph

## Related

- `../agents/AGENTS.md` - LLM provider infrastructure
- `../memory/schemas/AGENTS.md` - Canonical record definitions
- `../storage/AGENTS.md` - Where records are persisted
- `../graph/AGENTS.md` - Where records are indexed
