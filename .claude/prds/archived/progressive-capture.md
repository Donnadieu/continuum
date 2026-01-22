---
name: progressive-capture
description: Progressive capture system for user-driven memory refinement through intelligent prompts
status: complete
created: 2026-01-09T05:44:14Z
---

# PRD: Progressive Capture

## Executive Summary

Implement a progressive capture system that enables Continuum to learn from users through intelligent prompting. The system identifies low-confidence entities in the knowledge graph, generates contextual questions, and applies user corrections to both canonical storage and the Neo4j index. This creates a feedback loop where user interactions continuously improve memory accuracy.

## Problem Statement

### What problem are we solving?

After initial data ingestion (email, calendar, etc.), Continuum extracts entities and relationships with varying confidence levels. Many extracted facts are uncertain:

- Relationship types between people are often inferred but not confirmed
- Episode significance is unknown without user context
- Duplicate entities may exist (same person, different names)
- Some extracted entities may be incorrect or irrelevant

Without user feedback, these uncertainties persist and degrade the quality of responses.

### Why is this important now?

- The core extraction pipeline (Weeks 1-8) is complete
- Neo4j is indexed with entities that need refinement
- Canonical records are stored but lack verification
- Users have no way to correct or improve their memory graph
- This is the final piece needed for MVP completion

## User Stories

### Primary Persona: Continuum User

A professional who has connected their email and calendar to Continuum and wants the AI to accurately understand their relationships and history.

### User Journeys

**Journey 1: Relationship Clarification**

> "I see Continuum extracted 'John Smith' from my emails, but it doesn't know he's my manager. When I answer the prompt 'How would you describe your relationship with John Smith?', the system should remember this permanently."

**Journey 2: Entity Confirmation**

> "Continuum found someone named 'Sarah' in my calendar. I've never heard of this person - maybe it was a typo or someone else's meeting. I should be able to dismiss this entity."

**Journey 3: Duplicate Resolution**

> "There are two 'Mike Johnson' entries - one from my work email and one from personal. They're the same person and should be merged."

**Journey 4: Episode Significance**

> "Continuum found a meeting from 2 years ago. It asks 'How significant was this event?' I can mark it as 'Major' because it was when I got promoted."

### Acceptance Criteria

1. Users see pending prompts on their dashboard
2. Prompts include context (entity name, type, source)
3. Users can select from predefined options or enter custom answers
4. Users can skip prompts (show later) or dismiss permanently
5. Answers update both canonical storage AND Neo4j index
6. Confidence scores update to 1.0 for verified entities
7. System generates new prompts automatically for low-confidence entities

## Requirements

### Functional Requirements

#### FR1: Prompt Queue System

- Store prompts in Supabase Postgres with user isolation (RLS)
- Support prompt types: relationship, preference, significance, disambiguation, confirmation
- Track prompt status: pending, answered, skipped, dismissed, expired
- Priority ordering for prompt display
- Expiration and "show after" scheduling for skipped prompts

#### FR2: Confidence Scoring

- Query Neo4j for entities with confidence below threshold (default 0.7)
- Identify relationships without type classification
- Find episodes with default significance (0.5)
- Detect potential duplicate entities by name matching
- Generate appropriate prompts for each low-confidence scenario

#### FR3: Answer Application

- Apply user answers to canonical JSON storage
- Update Neo4j index with verified information
- Set confidence to 1.0 for user-verified entities
- Mark entities with `is_verified: true` flag
- Increment version numbers on updates

#### FR4: Prompt UI

- Display prompts in dashboard sidebar
- Card-based UI with question, options, and context
- Multiple choice with optional custom input
- Skip and dismiss actions
- Loading states during submission
- Empty state when no prompts available

### Non-Functional Requirements

#### NFR1: Performance

- Prompt generation should complete in < 2 seconds
- Answer application should complete in < 500ms
- Dashboard should load prompts in < 1 second

#### NFR2: Data Consistency

- All corrections must update BOTH storage and Neo4j
- Use transactions where possible
- Handle partial failures gracefully

#### NFR3: User Experience

- Prompts should feel conversational, not interrogative
- Limit to 10 prompts displayed at once
- Auto-refresh prompt list after actions

## Technical Architecture

### Infrastructure

| Component              | Technology                                        |
| ---------------------- | ------------------------------------------------- |
| Prompt Queue           | Supabase Postgres (session/metadata table)        |
| Corrections Applied To | Supabase Storage (canonical JSON) + Neo4j (index) |
| Confidence Analysis    | Neo4j queries for low-confidence entities         |

### New Files

**Backend:**

- `backend/services/prompt_queue.py` - Prompt queue management
- `backend/services/confidence.py` - Confidence scoring and prompt generation
- `backend/api/v1/prompts.py` - REST API endpoints

**Frontend:**

- `frontend/src/components/prompts/PromptCard.tsx` - Single prompt display
- `frontend/src/components/prompts/PromptQueue.tsx` - Prompt list with mutations

**Database:**

- `supabase/migrations/xxx_create_user_prompts.sql` - Prompt table schema

### API Endpoints

| Method | Endpoint                       | Description               |
| ------ | ------------------------------ | ------------------------- |
| GET    | `/api/v1/prompts`              | List pending prompts      |
| POST   | `/api/v1/prompts/{id}/respond` | Submit answer             |
| POST   | `/api/v1/prompts/{id}/skip`    | Skip for later            |
| POST   | `/api/v1/prompts/{id}/dismiss` | Permanently dismiss       |
| GET    | `/api/v1/prompts/stats`        | Get prompt statistics     |
| POST   | `/api/v1/prompts/generate`     | Trigger prompt generation |

## Success Criteria

### Measurable Outcomes

1. **Prompt Response Rate**: > 60% of displayed prompts receive responses (not dismissed)
2. **Verification Coverage**: > 50% of extracted entities verified within 30 days
3. **Confidence Improvement**: Average entity confidence increases from ~0.6 to ~0.85
4. **Data Consistency**: 100% of answers applied to both Storage and Neo4j

### Key Metrics

- Prompts generated per user per day
- Prompts answered vs skipped vs dismissed
- Time to answer (engagement metric)
- Entity confidence score distribution over time

## Constraints & Assumptions

### Technical Constraints

- Must use existing Supabase Postgres for prompt storage (not separate DB)
- Must maintain backward compatibility with existing canonical schema
- Neo4j must remain the source of truth for graph queries

### Assumptions

- Users will engage with 2-5 prompts per session
- Low-confidence threshold of 0.7 captures meaningful uncertainty
- Relationship type options cover 80% of professional relationships

### Timeline Constraints

- Part of Weeks 9-10 implementation
- Prerequisites: Weeks 1-8 complete (extraction pipeline, Neo4j indexed)

## Out of Scope

The following are explicitly NOT part of this PRD:

1. **Automated learning** - System does not learn patterns from answers
2. **Prompt recommendations** - No ML-based prompt prioritization
3. **Bulk operations** - No "answer all similar" functionality
4. **Undo/history** - No ability to reverse previous answers
5. **Entity merging UI** - Disambiguation prompts suggest merge, but don't implement complex merge logic
6. **Mobile-specific UI** - Desktop-first, responsive but not mobile-optimized

## Dependencies

### External Dependencies

- Supabase Postgres (prompt storage)
- Supabase Storage (canonical records)
- Neo4j (graph index and queries)

### Internal Dependencies

- `backend/storage/interface.py` - StorageService for canonical updates
- `backend/graph/service.py` - Neo4jService for graph updates
- `backend/memory/schemas/base.py` - URN utilities
- `frontend/src/lib/api.ts` - API client

### Prerequisite Work

- Week 1-8 complete (extraction pipeline operational)
- Query interface returning results
- Neo4j indexed with extracted entities
- Canonical files persisted in Storage

## Implementation Notes

### Parallel Agent Strategy

This feature can be implemented with 3 parallel agents:

1. **Agent 1: Prompt Queue System** - Backend service + API
2. **Agent 2: Confidence Scoring** - Neo4j queries + prompt generation
3. **Agent 3: Prompt UI** - React components + dashboard integration

### Database Schema

```sql
CREATE TABLE user_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users NOT NULL,
    prompt_type TEXT NOT NULL,
    question TEXT NOT NULL,
    context TEXT,
    entity_id TEXT,
    entity_type TEXT,
    entity_name TEXT,
    options JSONB,
    allow_custom BOOLEAN DEFAULT true,
    status TEXT DEFAULT 'pending',
    answer TEXT,
    custom_input TEXT,
    answered_at TIMESTAMPTZ,
    priority INTEGER DEFAULT 0,
    show_after TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_prompts_user_status ON user_prompts(user_id, status);
ALTER TABLE user_prompts ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users access own prompts" ON user_prompts
    FOR ALL USING (auth.uid() = user_id);
```

## References

- Weekly Plan: `.claude/plans/weekly/week9-10-progressive-capture.md`
- Memory Schemas: `backend/memory/schemas/`
- Storage Interface: `backend/storage/interface.py`
- Graph Service: `backend/graph/service.py`
