# Plan: Parallel Personal Context for Chat

## Goal
Make every chat query check personal memory in parallel, augmenting responses with relevant personal context.

**Example:**
- Query: "What's the capital of Argentina?"
- Personal context found: "Omar traveled to Argentina Dec 2021"
- Response: "Buenos Aires. By the way, you visited there in December 2021!"

## Architecture

```
Query arrives
    ├── asyncio.gather() runs in PARALLEL:
    │   ├── Query analysis (existing flow)
    │   └── Personal context semantic search (NEW - high threshold 0.7+)
    │
    ├── Merge results (deduplicated)
    │
    └── Generate response with personal context section in LLM prompt
```

## Implementation

### 1. Create Personal Context Retriever
**New file: `backend/query/personal_context.py`**

```python
@dataclass
class PersonalContextItem:
    source_type: str  # person, episode, relationship
    source_id: str
    name: str
    relevance_score: float
    summary: str

class PersonalContextRetriever:
    async def retrieve_personal_context(
        self, user_id: str, query: str, threshold: float = 0.7, limit: int = 5
    ) -> List[PersonalContextItem]:
        # 1. Generate embedding for query
        # 2. Call memory_service.semantic_search with high threshold
        # 3. Transform and return results
```

### 2. Modify RetrievalOrchestrator
**File: `backend/query/retriever.py`**

```python
async def query(self, user_id: str, query: str) -> QueryResult:
    # Run BOTH in parallel
    query_analysis, personal_context = await asyncio.gather(
        self.analyzer.analyze(query),
        self.personal_context_retriever.retrieve_personal_context(user_id, query),
        return_exceptions=True,  # Don't fail if one fails
    )

    # Existing evidence retrieval
    evidence = await self.evidence_retriever.retrieve(...)

    # Merge personal context with evidence
    merged = self._merge_with_personal_context(evidence, personal_context)

    # Generate with enhanced prompt
    return await self.response_generator.generate(query, merged, personal_context)
```

### 3. Enhance Response Generator
**File: `backend/query/response.py`**

Add personal context section to LLM prompt:
```
PERSONAL CONTEXT (highly relevant to you):
[1] Person: Sarah Chen - Your colleague at Acme Corp
[2] Episode: Trip to Argentina - December 2021

RETRIEVED EVIDENCE:
[3] Entity: Buenos Aires (city)
...
```

### 4. Update Chat Response Schema
**File: `backend/api/v1/schemas/chat.py`**

```python
class PersonalContextUsed(BaseModel):
    source_type: str
    source_id: str
    name: str
    relevance_score: float

class ChatResponse(BaseModel):
    # ... existing fields ...
    personal_context_used: List[PersonalContextUsed] = []  # NEW
```

### 5. Wire Up Chat Endpoint
**File: `backend/api/v1/chat.py`**

- `send_message()`: Include `personal_context_used` in response
- `stream_message()`: Run parallel fetch before streaming starts

### 6. Add Configuration
**File: `backend/config/settings.py`**

```python
personal_context_threshold: float = 0.7
personal_context_limit: int = 5
personal_context_timeout: float = 3.0  # seconds
```

## Files to Modify

| File | Action |
|------|--------|
| `backend/query/personal_context.py` | CREATE - New retriever service |
| `backend/query/retriever.py` | MODIFY - Add parallel execution |
| `backend/query/response.py` | MODIFY - Enhanced prompt with personal context |
| `backend/api/v1/schemas/chat.py` | MODIFY - Add PersonalContextUsed schema |
| `backend/api/v1/chat.py` | MODIFY - Wire up to endpoints |
| `backend/config/settings.py` | MODIFY - Add configuration |

## Edge Cases

1. **Neo4j unavailable**: Return empty personal context, continue normally
2. **Timeout**: Use `asyncio.wait_for()` with 3s timeout
3. **Duplicates**: Deduplicate by `source_id`, personal context takes priority
4. **Both tasks fail**: Fall back to "I don't have enough information"

## Verification

1. Start backend: `uv run uvicorn backend.main:app --reload`
2. Seed test data with a known entity (e.g., "Argentina trip")
3. Query: "What's the capital of Argentina?"
4. Verify response includes personal context reference
5. Check `personal_context_used` array in API response
6. Test streaming endpoint similarly
7. Run existing tests: `uv run pytest tests/test_api/test_chat.py`
