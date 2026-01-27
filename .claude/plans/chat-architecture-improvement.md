# Chat Architecture Improvement Plan

## Overview

Transform the chat system from hardcoded pattern matching to an intelligent, privacy-first architecture that always leverages the "brain" (Neo4j) and uses LLM for both query understanding and memory extraction.

---

## Scope

| Component | Current State | Target State |
|-----------|---------------|--------------|
| Query routing | Hardcoded `startswith("who is")` | LLM-based intent analysis for all queries |
| Privacy | Raw PII sent to OpenAI | Anonymized tokens, de-anonymized on response |
| Neo4j usage | Only for specific query types | Consulted for all relevant queries |
| Memory extraction | Pattern-based ("She is my wife") | LLM-driven (decides what's worth storing) |

---

## Component 1: Remove Hardcoding

### Problem

`backend/api/v1/chat.py` has explicit pattern matching:

```python
if message_lower.startswith("who is"):        # HARDCODED
    result = await orchestrator.who_is(...)
elif message_lower.startswith("how do i know"): # HARDCODED
    result = await orchestrator.how_do_i_know(...)
else:
    result = await orchestrator.query(...)      # General path (already intelligent)
```

This means:
- "Who is Sarah?" works, but "Tell me about Sarah" doesn't
- "How do I know John?" works, but "How did I meet John?" doesn't

### Solution

Route ALL queries through `orchestrator.query()` which already uses LLM-based intent classification.

### Files to Modify

- `backend/api/v1/chat.py` - Remove hardcoded branches
- `backend/query/retriever.py` - Enhance `query()` to handle all intents
- `backend/query/analysis.py` - Add self-referential detection to QueryAnalyzer

### Implementation

1. Delete the `startswith("who is")` and `startswith("how do i know")` branches
2. Move self-referential detection (`is_self_referential_query()`) into QueryAnalyzer
3. Ensure QueryAnalyzer returns intent types: `who_is`, `how_do_i_know`, `self_referential`, `general`, etc.
4. Have `query()` method dispatch based on analyzed intent

### Result

```python
# Before (hardcoded)
if message.startswith("who is"):
    result = await orchestrator.who_is(...)

# After (intelligent)
result = await orchestrator.query(user_id, message, context)
# Internally: QueryAnalyzer determines intent, retrieves appropriately
```

---

## Component 2: Anonymization Layer

### Problem

When querying OpenAI, we send:
- User's query: "Who is Kelsey?"
- Retrieved context: "Kelsey is your wife, you discussed tax forms..."

OpenAI sees real names, relationships, topics - PII exposure to third party.

### Solution

Create `AnonymizationService` that:
1. Scans outgoing text for PII (names, emails, dates, locations, topics)
2. Replaces with consistent tokens: `[PERSON_1]`, `[EMAIL_1]`, `[DATE_1]`
3. Stores mapping for this request
4. De-anonymizes the LLM response before returning to user

### Files to Create/Modify

- `backend/services/anonymization.py` (NEW) - AnonymizationService
- `backend/query/response.py` - Wrap LLM calls with anonymization
- `backend/llm/providers/openai.py` - Optional: integrate at provider level

### Implementation

```python
# backend/services/anonymization.py

class AnonymizationService:
    def __init__(self):
        self.token_map: Dict[str, str] = {}  # "Kelsey" -> "[PERSON_1]"
        self.reverse_map: Dict[str, str] = {}  # "[PERSON_1]" -> "Kelsey"
        self.counters = {"PERSON": 0, "EMAIL": 0, "DATE": 0, "TOPIC": 0}

    def anonymize(self, text: str, entities: List[str]) -> str:
        """Replace known entities with tokens."""
        result = text
        for entity in entities:
            if entity not in self.token_map:
                entity_type = self._classify_entity(entity)
                self.counters[entity_type] += 1
                token = f"[{entity_type}_{self.counters[entity_type]}]"
                self.token_map[entity] = token
                self.reverse_map[token] = entity
            result = result.replace(entity, self.token_map[entity])
        return result

    def deanonymize(self, text: str) -> str:
        """Replace tokens back with real values."""
        result = text
        for token, entity in self.reverse_map.items():
            result = result.replace(token, entity)
        return result
```

### Flow

```
User: "Who is Kelsey?"
Retrieved: "Kelsey is your wife, emails about tax forms"
    ↓
Anonymize:
  Query: "Who is [PERSON_1]?"
  Context: "[PERSON_1] is your [RELATION_1], emails about [TOPIC_1]"
    ↓
OpenAI responds: "[PERSON_1] is your [RELATION_1]. You discussed [TOPIC_1]."
    ↓
De-anonymize: "Kelsey is your wife. You discussed tax forms."
    ↓
Return to user
```

### Entity Detection

Use a combination of:
1. **Known entities from Neo4j** - Names we've already extracted
2. **NER (Named Entity Recognition)** - For new names in user messages
3. **Pattern matching** - Emails, dates, phone numbers

---

## Component 3: Always Query Neo4j

### Problem

Currently, some paths skip Neo4j entirely:
- Self-referential queries ("Who am I?") only use user profile
- General conversation doesn't check for relevant context

### Solution

For every query (except pure greetings), check Neo4j for relevant context.

### Implementation

1. **QueryAnalyzer** classifies query intent
2. Based on intent, determine which Neo4j queries to run:
   - `who_is` → entity lookup, relationships, episodes
   - `how_do_i_know` → relationships, first meeting episode
   - `when` → episodes with time filter
   - `general` → semantic search for any relevant context
3. **Always run semantic search** as fallback
4. **Graceful degradation** - If Neo4j unavailable, continue with conversational response

### Files to Modify

- `backend/query/retriever.py` - Consolidate retrieval logic
- `backend/query/evidence.py` - Ensure all paths hit Neo4j

### Query Strategy Matrix

| Intent | Entity Lookup | Relationships | Episodes | Semantic Search |
|--------|---------------|---------------|----------|-----------------|
| who_is | ✅ | ✅ | ✅ | ✅ |
| how_do_i_know | ✅ | ✅ | ✅ | ❌ |
| when/event | ❌ | ❌ | ✅ | ✅ |
| self_referential | ❌ | ✅ | ✅ | ❌ |
| general | ❌ | ❌ | ❌ | ✅ |
| greeting | ❌ | ❌ | ❌ | ❌ |

---

## Component 4: LLM-Driven Memory Extraction

### Problem

Current extraction is pattern-based:
- "She is my wife" → triggers relationship extraction
- "I work at Google" → triggers self-fact extraction
- Novel phrasings are missed

### Solution

After every user message, use LLM to analyze:
1. Did the user provide new information about themselves?
2. Did the user provide new information about someone else?
3. What facts/relationships should be stored?

### Files to Create/Modify

- `backend/services/memory_extractor.py` (NEW) - LLM-driven extraction
- `backend/api/v1/chat.py` - Call extractor after processing message

### Implementation

```python
# backend/services/memory_extractor.py

EXTRACTION_PROMPT = """
Analyze this message for information worth remembering.

Message: {message}
Conversation context: {context}

Extract any of the following if present:
1. Facts about the user (job, location, preferences)
2. Relationships ("X is my wife", "Y is my colleague")
3. Facts about other people
4. Preferences or opinions

Return JSON:
{
  "self_facts": [{"field": "job", "value": "engineer at Google"}],
  "relationships": [{"person": "Kelsey", "type": "wife", "confidence": 0.95}],
  "person_facts": [{"person": "John", "fact": "works at Apple"}],
  "preferences": [{"topic": "coffee", "preference": "prefers oat milk"}],
  "nothing_to_extract": false
}

If nothing worth storing, return {"nothing_to_extract": true}
"""

class MemoryExtractor:
    async def extract(self, message: str, context: List[dict]) -> ExtractionResult:
        response = await self.llm.chat(
            system=EXTRACTION_PROMPT.format(message=message, context=context)
        )
        return self._parse_and_store(response)
```

### Flow

```
User: "By the way, my brother John just started at Apple"
    ↓
MemoryExtractor analyzes with LLM
    ↓
Extracts:
  - relationship: {"person": "John", "type": "brother"}
  - person_fact: {"person": "John", "fact": "works at Apple"}
    ↓
Stores to Supabase Storage + Indexes in Neo4j
    ↓
Future query "Who is John?" returns: "John is your brother. He works at Apple."
```

### When to Run

- Run extraction on every user message (async, don't block response)
- Skip for very short messages (< 5 words) that are clearly conversational
- Rate limit to avoid excessive LLM calls

---

## Architecture After Changes

```
User Message
    ↓
┌─────────────────────────────────────────────────────────────┐
│                    QueryAnalyzer (LLM)                       │
│  - Classifies intent (who_is, how_do_i_know, general, etc.) │
│  - Extracts entities mentioned                               │
│  - Determines if Neo4j lookup needed                         │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│                  EvidenceRetriever                           │
│  - Queries Neo4j based on intent                             │
│  - Entity lookup, relationships, episodes, semantic search   │
│  - Deduplicates and ranks evidence                           │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│                 AnonymizationService                         │
│  - Replaces PII with tokens before LLM call                  │
│  - Stores mapping for de-anonymization                       │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│                  ResponseGenerator (LLM)                     │
│  - Generates response with anonymized context                │
│  - OpenAI never sees real names/PII                          │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│              De-anonymize + Return Response                  │
└─────────────────────────────────────────────────────────────┘
    ↓ (async, parallel)
┌─────────────────────────────────────────────────────────────┐
│                 MemoryExtractor (LLM)                        │
│  - Analyzes message for new facts/relationships              │
│  - Stores to Supabase Storage → Indexes in Neo4j             │
└─────────────────────────────────────────────────────────────┘
```

---

## Files Summary

### New Files

| File | Purpose |
|------|---------|
| `backend/services/anonymization.py` | PII anonymization/de-anonymization |
| `backend/services/memory_extractor.py` | LLM-driven memory extraction |

### Modified Files

| File | Changes |
|------|---------|
| `backend/api/v1/chat.py` | Remove hardcoded routing, call memory extractor |
| `backend/query/retriever.py` | Consolidate query methods into unified `query()` |
| `backend/query/analysis.py` | Add self-referential detection, improve intent classification |
| `backend/query/response.py` | Integrate anonymization around LLM calls |
| `backend/query/evidence.py` | Ensure all intents query Neo4j appropriately |

---

## Verification

### Test Cases

1. **Query variations all work:**
   - "Who is Kelsey?" ✓
   - "Tell me about Kelsey" ✓
   - "What do you know about Kelsey?" ✓

2. **Anonymization working:**
   - Check logs: OpenAI requests contain `[PERSON_1]` not real names
   - Response contains real names (de-anonymized)

3. **Neo4j always queried:**
   - Check logs: Every non-greeting query hits Neo4j
   - Graceful fallback when Neo4j unavailable

4. **Memory extraction working:**
   - Say "My sister Emily lives in Austin"
   - Later ask "Who is Emily?" → Returns "Emily is your sister. She lives in Austin."

### Manual Testing

```bash
# Start backend
uv run uvicorn backend.main:app --reload --port 8000

# Test query variations
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"message": "Tell me about Kelsey"}'

# Check anonymization in logs
grep "PERSON_1" logs/

# Test memory extraction
curl -X POST http://localhost:8000/api/v1/chat \
  -d '{"message": "My brother Mike works at Tesla"}'
# Then:
curl -X POST http://localhost:8000/api/v1/chat \
  -d '{"message": "Who is Mike?"}'
```

---

## Dependencies

- No new external dependencies required
- Uses existing LLM provider infrastructure
- Uses existing Neo4j and Storage services

---

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Increased LLM calls (extraction on every message) | Rate limiting, skip short messages, async processing |
| Anonymization misses some PII | Use NER + known entities from Neo4j + patterns |
| Query analysis misclassifies intent | Fallback to semantic search always works |
| Neo4j downtime | Graceful degradation to conversational response |

---

## Order of Implementation

1. **Remove hardcoding** (simplest, immediate improvement)
2. **Anonymization layer** (privacy-critical)
3. **Always query Neo4j** (ties into unified query path)
4. **LLM-driven extraction** (can be added incrementally)
