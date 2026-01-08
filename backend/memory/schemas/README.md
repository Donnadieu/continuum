# Memory Schemas

Cognitive memory layer implementing JSON-LD canonical records per Technical Spec v3.

## Overview

This module defines the canonical record format for Continuum's cognitive memory system. All memory records use JSON-LD structure with `@context`, `@type`, and `@id` fields for semantic interoperability.

## Base Structures (`base.py`)

### `CanonicalRecord`

Base class for all memory records providing:

- **JSON-LD structure**: `@context`, `@type`, `@id` fields
- **User isolation**: `user_id` field for Row Level Security (RLS)
- **Timestamps**: `created_at`, `updated_at` tracking
- **Versioning**: `version` field for optimistic concurrency control

### URN Identifier System

Records use URN identifiers in the format:
```
urn:continuum:{type}:{user_id}:{record_id}
```

Example: `urn:continuum:evidence:abc123:def456`

### Reference Links

- `RefLink`: Reference to another canonical record with optional confidence score
- `EvidenceRefLink`: Typed reference for linking claims to evidence

## Record Types

### Claims (`claim.py`)

- `ClaimRecord`: Factual claims with confidence scores and verification status
- Supports evidence linking via `EvidenceRefLink` references

### Evidence (`evidence.py`)

- `EvidenceRecord`: Source evidence backing claims
- Links to raw artifacts (emails, notes, etc.)

### Preferences (`preference.py`)

- `PreferenceRecord`: User preferences and settings
- `CoreValueRecord`: User's core values and priorities

### Semantic Knowledge (`semantic.py`)

- `SemanticKnowledgeRecord`: Domain knowledge and facts
- `KnowledgeDomainRecord`: Categorization of knowledge areas

### Narratives (`narrative.py`)

- `AutobiographicalNarrativeRecord`: Generated life narratives
- `NarrativeChapterRecord`: Chapters within narratives

### Reasoning (`reasoning.py`)

- `ReasoningPatternRecord`: User's reasoning patterns
- `CommunicationProfileRecord`: Communication style profiles

### Decisions (`decision.py`)

- `DecisionRecord`: Historical decisions with context
- `DecisionPatternRecord`: Patterns in decision-making

## Storage Integration

Records generate storage paths via `to_storage_path()`:
```
{user_id}/{type}/{record_id}.json
```

Use with `backend/storage/` services for persistence.

## Usage Example

```python
from backend.memory.schemas.claim import ClaimRecord
from backend.memory.schemas.base import create_urn

# Create a new claim
claim = ClaimRecord(
    id=create_urn("claim", user_id),
    user_id=str(user_id),
    content="User prefers morning meetings",
    confidence=0.85,
    verification_status="verified"
)

# Get storage path
path = claim.to_storage_path()
# -> "{user_id}/ClaimRecord/{record_id}.json"
```
