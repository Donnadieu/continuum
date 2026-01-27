# Chat Experience Enhancement Plan

## Summary

Fix the chat experience to make Continuum self-aware (knows the user), show actual evidence content instead of blanks, and integrate progressive capture for proactive knowledge building.

## Current Issues

1. **Blank Evidence**: Evidence cards show empty quotes/unavailable - actual `extracted_text` not flowing to frontend
2. **No Self-Identity**: Chat says "I don't know who you are" - onboarding data in PostgreSQL not used
3. **No Source Attribution**: Doesn't recognize user's name variations (Omar, ODM, Omar Donadieu) as "you"
4. **Formal Tone**: Responses too corporate - needs conversational personality
5. **Missing Progressive Capture**: Low-confidence entities not triggering inline prompts
6. **Frontend Mock Data**: `chat.tsx` uses `MOCK_MESSAGES` - not connected to real API

---

## Phase 1: Fix Blank Evidence (Critical)

### Root Cause
- `response.py:_build_citations()` creates generic excerpts like `"Entity: Kelsey (person)"` instead of using `evidence_content` text
- `chat.py` passes `citation.excerpt` (generic) to `EvidenceItem.source_snippet`

### Files to Modify

**`backend/query/response.py`** (~line 310-350)
- In `_build_citations()`, check for `evidence_content` field first
- If present, use `evidence_content[0]["text"]` as excerpt
- Fall back to generic description only if no evidence content

**`backend/api/v1/chat.py`** (~line 139-152)
- Ensure `source_snippet` uses enriched excerpt

### Verification
- Query "who is Kelsey"
- Evidence cards should show actual email content, not blanks

---

## Phase 2: Self-Identity Awareness (Critical)

### Root Cause
- Chat prompts don't include user profile data
- No detection of self-referential queries ("who am I?")

### Files to Modify

**`backend/query/retriever.py`**
- Add `user_profile` parameter to `query()` method
- Add `_is_self_query()` to detect "who am I", "tell me about myself"
- Add `who_am_i()` method returning user profile data

**`backend/query/response.py`**
- Add `RESPONSE_GENERATION_WITH_IDENTITY_PROMPT` with `{user_name}` and `{user_context}` placeholders
- Add `generate_with_identity()` method that injects user profile

**`backend/api/v1/chat.py`**
- Build `user_profile` dict from `current_user` fields (display_name, profession, location, about)
- Pass to orchestrator

### Verification
- Ask "who am I?" - should respond with user's name and profile info
- Ask "who is Kelsey?" - response should use "your" (e.g., "Kelsey exchanged emails with you")

---

## Phase 3: Source Attribution

### Files to Modify

**`backend/query/evidence.py`**
- Add `_build_user_aliases()` to create set of name variations from email/display_name
- Add `is_current_user(name)` to check if name matches user

**`backend/query/response.py`**
- In `_format_evidence_for_prompt()`, replace user's name with "you/your" in evidence text

### Verification
- Query about email from "ODM" - should recognize as user's email, not third party

---

## Phase 4: Conversational Tone (Medium)

### Files to Modify

**`backend/query/response.py`**
- Update `CONVERSATIONAL_PROMPT` to be friendly and casual
- Replace formal phrases:
  - "Based on the retrieved evidence" → "From what I found"
  - "the data sources" → "your emails/calendar/notes"
  - "I was unable to find" → "I couldn't find"

### Verification
- Check responses sound natural, not corporate

---

## Phase 5: Progressive Capture in Chat (High)

### Files to Modify

**`backend/api/v1/schemas/chat.py`**
- Add `SuggestedPrompt` model (prompt_type, question, entity_id, entity_name, options)
- Add `suggested_prompts: List[SuggestedPrompt]` to `ChatResponse`

**`backend/api/v1/chat.py`**
- After generating response, check entities for confidence < 0.7
- Generate inline prompts using existing `PromptGenerator`
- Limit to 2 prompts per response

**`frontend/src/types/index.ts`**
- Add `SuggestedPrompt` TypeScript interface

**`frontend/src/components/chat/ChatMessage.tsx`**
- Render inline prompts after assistant messages
- Add quick-answer buttons (Colleague, Friend, Family, etc.)
- Wire up to prompt respond API

### Verification
- Ask about unknown person - should see inline prompt "Who is X to you?"
- Answer prompt - should update Neo4j graph

---

## Phase 6: Connect Frontend to Real API

### Files to Modify

**`frontend/src/pages/chat.tsx`**
- Remove `MOCK_MESSAGES`
- Add API call to `POST /api/v1/chat` in `handleSendMessage()`
- Handle streaming response from `/api/v1/chat/stream`
- Display `suggested_prompts` from response

### Verification
- Send real message - should get RAG response with evidence
- Evidence panel should show actual content

---

## Implementation Order

| Phase | Effort | Priority |
|-------|--------|----------|
| 1. Fix Blank Evidence | 2h | Critical |
| 2. Self-Identity | 3h | Critical |
| 3. Source Attribution | 2h | High |
| 4. Conversational Tone | 1h | Medium |
| 5. Progressive Capture | 4h | High |
| 6. Connect Frontend | 3h | High |

**Total: ~15 hours**

---

## Critical Files

```
backend/query/response.py      # Citation building, prompts, tone
backend/query/retriever.py     # Self-query detection, user profile injection
backend/query/evidence.py      # User alias detection
backend/api/v1/chat.py         # Pass user profile, add suggested_prompts
backend/api/v1/schemas/chat.py # Add SuggestedPrompt schema
frontend/src/pages/chat.tsx    # Connect to real API, render prompts
frontend/src/components/chat/ChatMessage.tsx  # Inline prompt UI
```

---

## Testing Approach

### Manual Testing
1. "who is Kelsey" → Evidence shows actual email text (not blank)
2. "who am I" → Returns user's name and profile
3. "who is Kelsey" → Response uses "you" instead of "Omar Donadieu Mercado"
4. Response tone is casual, not formal
5. Low-confidence entities show inline prompts
6. Frontend displays real API responses

### Backend Tests
```bash
uv run pytest tests/test_query/ -v
uv run pytest tests/test_api/test_chat.py -v
```
