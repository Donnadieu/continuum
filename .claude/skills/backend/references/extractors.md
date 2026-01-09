# Extractors for Continuum

**Read this file when:** Building or modifying LLM-powered extraction pipelines,
working with raw data processing, or creating new extractor types

This document covers the extractor system that transforms raw data (emails,
calendar events, contacts) into canonical memory records.

## Overview

Extractors:
- Accept raw data from sync workers
- Use LLM to extract structured information
- Create canonical memory records
- Store records via StorageService
- Index records in Neo4j graph

## Extractor Pattern

All extractors follow this pattern:

```python
from backend.extractors.base import BaseExtractor
from backend.memory.schemas import PersonRecord

class PersonExtractor(BaseExtractor):
    """Extract person entities from contact/email data."""

    def __init__(
        self,
        llm_provider=None,
        storage_service=None,
        graph_service=None,
    ):
        self._llm = llm_provider
        self._storage = storage_service
        self._graph = graph_service

    @property
    def llm(self):
        if self._llm is None:
            from backend.agents import get_llm_provider
            self._llm = get_llm_provider()
        return self._llm

    @property
    def storage(self):
        if self._storage is None:
            from backend.storage import get_storage_service
            self._storage = get_storage_service()
        return self._storage

    @property
    def graph(self):
        if self._graph is None:
            from backend.graph import Neo4jService
            self._graph = Neo4jService()
        return self._graph

    async def extract(
        self,
        user_id: str,
        data: dict,
    ) -> list[PersonRecord]:
        # 1. Format prompt with data
        prompt = self._format_prompt(data)

        # 2. Call LLM
        response = await self.llm.complete(prompt)

        # 3. Parse response to records
        records = self._parse_response(user_id, response)

        # 4. Store and index
        for record in records:
            await self._store_and_index(record)

        return records
```

## Available Extractors

### PersonExtractor

Extracts person entities from contacts and emails:

```python
from backend.extractors import PersonExtractor

extractor = PersonExtractor()
persons = await extractor.extract(
    user_id="user123",
    data={
        "contacts": [...],
        "email_senders": [...],
    }
)
```

**Output:** List of person records with:
- Name, email, phone
- Organization, job title
- Relationship context

### RelationshipExtractor

Extracts relationships between entities:

```python
from backend.extractors import RelationshipExtractor

extractor = RelationshipExtractor()
relationships = await extractor.extract(
    user_id="user123",
    data={
        "emails": [...],  # Email threads
        "calendar": [...],  # Meeting attendees
    }
)
```

**Output:** List of relationship records with:
- Source entity, target entity
- Relationship type (knows, works_with, reports_to)
- Evidence references

### EventExtractor

Extracts episodes from calendar and email:

```python
from backend.extractors import EventExtractor

extractor = EventExtractor()
episodes = await extractor.extract(
    user_id="user123",
    data={
        "calendar_events": [...],
        "email_threads": [...],
    }
)
```

**Output:** List of episode records with:
- Event type, title, description
- Start/end times
- Participants, location

### FactExtractor

Extracts semantic knowledge and claims:

```python
from backend.extractors import FactExtractor

extractor = FactExtractor()
facts = await extractor.extract(
    user_id="user123",
    data={
        "email_body": "...",
        "context": "work communication",
    }
)
```

**Output:** List of claim/knowledge records with:
- Claim text
- Confidence score
- Evidence references

## Extraction Prompts

Prompts are module-level constants:

```python
PERSON_EXTRACTION_PROMPT = """
Extract person entities from the following data.
Return a JSON array of person objects with:
- name: Full name
- email: Email address (if available)
- organization: Company/organization (if available)
- job_title: Job title (if available)
- relationship_context: How this person relates to the user

Data:
{data}

Return only valid JSON, no explanation.
"""
```

## Dependency Injection (Testing)

For testing, inject mock services:

```python
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_person_extraction():
    # Mock LLM response
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = '''
    [{"name": "John Doe", "email": "john@example.com"}]
    '''

    # Mock storage
    mock_storage = AsyncMock()
    mock_storage.write_memory.return_value = None

    # Mock graph
    mock_graph = AsyncMock()
    mock_graph.index_record.return_value = None

    extractor = PersonExtractor(
        llm_provider=mock_llm,
        storage_service=mock_storage,
        graph_service=mock_graph,
    )

    records = await extractor.extract("user123", {"contacts": [...]})

    assert len(records) == 1
    assert records[0].name == "John Doe"
    mock_storage.write_memory.assert_called_once()
```

## Error Handling

Handle LLM parsing failures gracefully:

```python
async def extract(self, user_id: str, data: dict) -> list[Record]:
    try:
        response = await self.llm.complete(prompt)
        records = self._parse_response(user_id, response)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM response: {e}")
        return []  # Return empty, don't crash
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise  # Re-raise unexpected errors

    return records
```

## Content Limits

LLM context is limited:

```python
MAX_CONTENT_LENGTH = 8000  # Characters

def _format_prompt(self, data: dict) -> str:
    content = json.dumps(data)
    if len(content) > MAX_CONTENT_LENGTH:
        content = content[:MAX_CONTENT_LENGTH] + "..."
    return PROMPT_TEMPLATE.format(data=content)
```

## Storage and Indexing

After extraction, records are:

1. **Stored** in Supabase/S3:
```python
await self.storage.write_memory(
    user_id=record.user_id,
    memory_type="person",
    record_id=record_id,
    data=record.model_dump(by_alias=True),
)
```

2. **Indexed** in Neo4j with embeddings:
```python
embedding = await self.llm.embed(record.summary)
await self.graph.index_record(record, embedding)
```

## Creating New Extractors

1. Create file in `backend/extractors/`:

```python
# backend/extractors/topic.py
from backend.extractors.base import BaseExtractor
from backend.memory.schemas import SemanticKnowledgeRecord

TOPIC_EXTRACTION_PROMPT = """..."""

class TopicExtractor(BaseExtractor):
    async def extract(
        self,
        user_id: str,
        data: dict,
    ) -> list[SemanticKnowledgeRecord]:
        # Implementation
        ...
```

2. Export from `__init__.py`:

```python
# backend/extractors/__init__.py
from .topic import TopicExtractor

__all__ = [..., "TopicExtractor"]
```

3. Add tests:

```python
# tests/extractors/test_topic_extractor.py
@pytest.mark.asyncio
async def test_topic_extraction():
    ...
```

## Pitfalls

1. **Always wrap LLM JSON parsing** in try/except
2. **Test with mock LLM** - real API calls are slow and costly
3. **Respect MAX_CONTENT_LENGTH** - truncate large inputs
4. **Use lazy initialization** via @property for services
5. **Each extraction creates records AND indexes them** - be aware of side effects

## Related Files

- `backend/extractors/person.py` - PersonExtractor
- `backend/extractors/relationship.py` - RelationshipExtractor
- `backend/extractors/event.py` - EventExtractor
- `backend/extractors/fact.py` - FactExtractor
- `backend/agents/` - LLM provider infrastructure
- `backend/memory/schemas/` - Record definitions
