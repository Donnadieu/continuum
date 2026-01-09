# Memory Tests

Tests for canonical memory schemas (Pydantic models).

## Quick Reference

- **Primary files**: `test_schemas.py`
- **Tests**: `backend/memory/schemas/`
- **Fixtures needed**: Minimal - schemas are Pydantic models (no DB required)

## Key Patterns

- Test schema validation (required fields, constraints)
- Test URN generation and parsing
- Test JSON-LD serialization with `by_alias=True`
- Test RefLink and cross-record references
- No database needed - these are pure Pydantic tests

## Common Tasks

### Test schema validation
```python
from backend.memory import ClaimRecord

def test_claim_record_validation():
    claim = ClaimRecord(
        user_id="user123",
        claim_text="Test claim",
        confidence=0.9,
    )
    assert claim.confidence == 0.9
    assert claim.user_id == "user123"
```

### Test required fields
```python
import pytest
from pydantic import ValidationError

def test_missing_required_field():
    with pytest.raises(ValidationError):
        ClaimRecord(user_id="user123")  # Missing claim_text
```

### Test confidence bounds
```python
def test_confidence_bounds():
    with pytest.raises(ValidationError):
        ClaimRecord(
            user_id="user123",
            claim_text="Test",
            confidence=1.5,  # > 1.0, should fail
        )
```

### Test JSON-LD serialization
```python
from backend.memory import ClaimRecord

def test_json_ld_output():
    claim = ClaimRecord(user_id="user123", claim_text="Test", confidence=0.8)
    json_ld = claim.model_dump(by_alias=True)

    assert "@context" in json_ld
    assert "@type" in json_ld
    assert "@id" in json_ld
```

### Test URN functions
```python
from backend.memory import create_urn, extract_id_from_urn

def test_urn_roundtrip():
    urn = create_urn("claim", "user123", "record456")
    assert urn == "urn:continuum:claim:user123:record456"

    parts = extract_id_from_urn(urn)
    assert parts == ("claim", "user123", "record456")
```

## Pitfalls

- Use `model_dump(by_alias=True)` to get JSON-LD field names
- These are NOT SQLAlchemy models - don't use DB session
- `user_id` is string type, not UUID

## Related

- `../AGENTS.md` - Test fixtures overview
- `../../backend/memory/schemas/AGENTS.md` - Schema definitions
