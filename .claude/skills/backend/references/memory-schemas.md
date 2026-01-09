# Memory Schemas for Continuum

**Read this file when:** Working with canonical memory records, JSON-LD
serialization, or the cognitive memory layer

This document covers the JSON-LD canonical record system that forms the
cognitive memory layer in Continuum.

## Overview

Memory schemas define structured records for storing extracted knowledge:
- All inherit from `CanonicalRecord` base class
- Use JSON-LD format with @context, @type, @id fields
- Store as JSON files in Supabase Storage or S3
- Index in Neo4j for relationship queries

## Base Classes

### CanonicalRecord

Base for all memory records:

```python
from pydantic import BaseModel, Field, ConfigDict

class CanonicalRecord(BaseModel):
    context: str = Field(
        alias='@context',
        default='https://schema.org',
    )
    type_name: str = Field(alias='@type')
    id: str = Field(alias='@id')
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)
```

### RefLink

Reference to another record:

```python
class RefLink(BaseModel):
    id: str = Field(alias='@id')  # URN of referenced record

# Usage
evidence_ref = RefLink(id="urn:continuum:evidence:user123:abc")
```

### EvidenceRefLink

Typed reference with explicit @type:

```python
class EvidenceRefLink(BaseModel):
    type_name: str = Field(alias='@type', default='EvidenceRecord')
    id: str = Field(alias='@id')
```

## URN Identifiers

All records use URN identifiers:

```python
from backend.memory import create_urn, extract_id_from_urn

# Create URN
urn = create_urn("claim", "user123", "record456")
# → "urn:continuum:claim:user123:record456"

# Parse URN
record_type, user_id, record_id = extract_id_from_urn(urn)
# → ("claim", "user123", "record456")
```

## Memory Record Types

### ClaimRecord

Factual claims with verification:

```python
from backend.memory.schemas import ClaimRecord

claim = ClaimRecord(
    user_id="user123",
    claim_text="John works at Acme Corp as Senior Engineer",
    confidence=0.85,
    verification_status="verified",  # verified, disputed, unverified
    evidence_refs=[
        EvidenceRefLink(id="urn:continuum:evidence:user123:ev1")
    ],
)
```

### EvidenceRecord

Source evidence backing claims:

```python
from backend.memory.schemas import EvidenceRecord

evidence = EvidenceRecord(
    user_id="user123",
    source_type="google_gmail",
    source_id="msg_abc123",
    excerpt="I'm now working at Acme Corp as a Senior Engineer",
    artifact_path="users/user123/raw/google_gmail/msg_abc123.json",
    extraction_date=datetime.utcnow(),
)
```

### EpisodeRecord

Events and experiences:

```python
from backend.memory.schemas import EpisodeRecord

episode = EpisodeRecord(
    user_id="user123",
    event_type="meeting",
    title="Team standup",
    description="Daily sync with engineering team",
    start_time=datetime(2024, 1, 15, 10, 0),
    end_time=datetime(2024, 1, 15, 10, 30),
    participants=["John Smith", "Jane Doe"],
    location="Conference Room A",
)
```

### PreferenceRecord

User preferences:

```python
from backend.memory.schemas import PreferenceRecord

pref = PreferenceRecord(
    user_id="user123",
    preference_type="communication",
    preference_text="Prefers email over Slack for important matters",
    confidence=0.7,
)
```

### SemanticKnowledgeRecord

Domain knowledge:

```python
from backend.memory.schemas import SemanticKnowledgeRecord

knowledge = SemanticKnowledgeRecord(
    user_id="user123",
    domain="software_engineering",
    topic="Python async patterns",
    knowledge_text="Familiar with asyncio, aiohttp, FastAPI async patterns",
    proficiency_level="expert",
)
```

### DecisionRecord

Decision history:

```python
from backend.memory.schemas import DecisionRecord

decision = DecisionRecord(
    user_id="user123",
    decision_text="Chose React over Vue for the new project",
    decision_date=datetime(2024, 1, 10),
    context="Needed strong TypeScript support",
    outcome="positive",
)
```

## Serialization

### To JSON-LD (for storage)

Always use `by_alias=True`:

```python
claim = ClaimRecord(user_id="user123", claim_text="Test", confidence=0.9)

# JSON-LD output
json_ld = claim.model_dump(by_alias=True)
# {
#   "@context": "https://schema.org",
#   "@type": "ClaimRecord",
#   "@id": "urn:continuum:claim:user123:abc123",
#   "user_id": "user123",
#   "claim_text": "Test",
#   "confidence": 0.9,
#   ...
# }
```

### From JSON-LD (from storage)

```python
data = await storage.read_memory(user_id, "claim", record_id)
claim = ClaimRecord.model_validate(data)
```

## Storage Paths

Records are stored at:
```
users/{user_id}/memories/{type}/{id}.json
```

Examples:
- `users/user123/memories/claim/abc123.json`
- `users/user123/memories/evidence/def456.json`
- `users/user123/memories/episode/ghi789.json`

## Creating New Record Types

```python
from backend.memory.schemas.base import CanonicalRecord
from pydantic import Field
from typing import Optional

class MyNewRecord(CanonicalRecord):
    type_name: str = Field(alias='@type', default='MyNewRecord')

    # Custom fields
    my_field: str = Field(description="Required field")
    optional_field: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
```

## Confidence Scores

All records support confidence scoring (0.0 to 1.0):

- 0.0-0.3: Low confidence (needs verification)
- 0.4-0.6: Medium confidence (uncertain)
- 0.7-0.9: High confidence (likely accurate)
- 1.0: Absolute certainty (explicit user confirmation)

## Pitfalls

1. **Always use `by_alias=True`** when serializing for JSON-LD output
2. **Don't use `class Config:`** - use `model_config = ConfigDict(...)` instead
3. **user_id is string** not UUID (for JSON storage compatibility)
4. **Validate confidence bounds** - must be 0.0 to 1.0
5. **URNs are immutable** - don't change @id after creation

## Testing Memory Schemas

```python
import pytest
from pydantic import ValidationError
from backend.memory import ClaimRecord

def test_claim_record_validation():
    claim = ClaimRecord(
        user_id="user123",
        claim_text="Test claim",
        confidence=0.9,
    )
    assert claim.confidence == 0.9
    assert claim.user_id == "user123"

def test_confidence_bounds():
    with pytest.raises(ValidationError):
        ClaimRecord(
            user_id="user123",
            claim_text="Test",
            confidence=1.5,  # > 1.0, should fail
        )

def test_json_ld_output():
    claim = ClaimRecord(user_id="user123", claim_text="Test", confidence=0.8)
    json_ld = claim.model_dump(by_alias=True)

    assert "@context" in json_ld
    assert "@type" in json_ld
    assert "@id" in json_ld
```
