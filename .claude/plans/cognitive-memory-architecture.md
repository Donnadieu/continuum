# Continuum: Cognitive Memory Architecture Implementation

## Vision Alignment

**What we're building:** Personal memory infrastructure — a structured, evidence-backed representation of human identity. The AI assistant is the interface, not the product.

**Core Principles:**
- Evidence-first invariant: Every claim traces to source or is labeled as inference
- Hybrid data approach: Extract what's clear, prompt for what's ambiguous
- Hybrid LLM: Cloud default (OpenAI), local model support (Ollama)
- Portability: JSON export + API-ready schema design

**90-Day Goal:** Beta users actively testing the system

---

## Current State: ~36% Schema Coverage

| Memory Layer | Status | Coverage |
|--------------|--------|----------|
| Episodic | Event exists, missing fields | 60% |
| Relationship | Good foundation | 80% |
| Preference | **MISSING** | 0% |
| Decision | **MISSING** | 0% |
| Reasoning Patterns | Partial | 30% |
| Working Memory | Conversation works | 50% |
| Autobiographical Narrative | **MISSING** | 0% |
| Provenance | Strong (RawArtifact+EvidenceLink) | 70% |
| Semantic Knowledge | **MISSING** | 0% |

---

## Implementation Phases (90 Days to Beta)

### Phase 1: Complete Cognitive Schema (Weeks 1-2)

**Goal:** Full 7-layer memory schema in database

**1.1 Enhance Existing Models**

`backend/db/models/event.py`:
- Add: `emotional_valence`, `significance_score`, `tags[]`
- Add: `last_accessed_at`, `access_count` (temporal dynamics)
- Add: `confidence`, `source_type` (provenance)

`backend/db/models/relationship.py`:
- Add: `trust_level`, `emotional_valence`, `how_met`
- Add: `first_interaction_date`, `last_interaction_date`, `interaction_count`
- Add: `shared_contexts[]`, `confidence`

`backend/db/models/conversation.py`:
- Add: `interface_type`, `context_summary`, `status`

**1.2 Create New Memory Models**

```
backend/db/models/
├── preference.py      # Preference, CoreValue
├── decision.py        # Decision, DecisionPattern
├── semantic.py        # SemanticKnowledge, KnowledgeDomain
├── narrative.py       # AutobiographicalNarrative
└── reasoning.py       # ReasoningPattern, CommunicationProfile
```

**1.3 Create Migration**

`migrations/versions/xxx_cognitive_memory_schema.py`

---

### Phase 2: Data Ingestion Pipeline (Weeks 3-4)

**Goal:** Google data flows into RawArtifacts with full evidence chain

**2.1 Google Sync Service**

`backend/integrations/google/sync.py`:
- Gmail sync → RawArtifact (type: email)
- Calendar sync → RawArtifact (type: calendar_event)
- Contacts sync → RawArtifact (type: contact)
- Incremental sync (delta tokens)
- Background job processing

**2.2 Raw Artifact Processing**

`backend/services/artifact_processor.py`:
- Content extraction and normalization
- Metadata extraction
- Status tracking (pending → processing → processed)

---

### Phase 3: Entity Extraction Agents (Weeks 5-6)

**Goal:** LLM-powered extraction creates structured entities with provenance

**3.1 LLM Abstraction Layer**

`backend/agents/llm_provider.py`:
- Abstract interface for LLM calls
- OpenAI implementation (default)
- Ollama implementation (local option)
- Model config from environment

**3.2 Extraction Agents**

`backend/agents/extractors/`:
- `person_extractor.py` → People entities
- `relationship_extractor.py` → Relationship entities
- `event_extractor.py` → Event/Episode entities
- `fact_extractor.py` → SemanticKnowledge entities

Each extractor:
- Takes RawArtifact as input
- Creates entities with confidence scores
- Creates EvidenceLink to source artifact
- Labels source_type (extracted vs inferred)

---

### Phase 4: Query Interface (Weeks 7-8)

**Goal:** Users can ask questions and get evidence-backed answers

**4.1 Retrieval Orchestrator**

`backend/agents/retriever.py`:
- Query understanding (what is user asking?)
- Entity resolution (who/what are they asking about?)
- Evidence assembly (gather supporting sources)
- Response generation with citations

**4.2 Chat API**

`backend/api/v1/chat.py`:
- POST /api/v1/chat/message
- Streaming response support
- Source citations in response
- Conversation history

**4.3 Chat UI**

`frontend/src/pages/chat.tsx`:
- Message input/output
- Evidence cards (expandable sources)
- Entity mentions (clickable)

---

### Phase 5: Progressive Capture (Weeks 9-10)

**Goal:** System prompts users to confirm/refine inferences

**5.1 Prompt Queue System**

`backend/services/prompt_queue.py`:
- Identify low-confidence inferences
- Generate clarification prompts
- Track user responses
- Update confidence on confirmation

**5.2 Prompt Types**

- Relationship clarification: "How would you describe your relationship with Sarah Chen?"
- Event significance: "Was this meeting important to you?"
- Preference confirmation: "You seem to prefer morning meetings. Is that right?"
- Entity disambiguation: "Are John Smith and J. Smith the same person?"

**5.3 Prompt UI**

`frontend/src/components/prompts/`:
- Prompt cards in dashboard
- Quick response buttons
- "Tell me more" expansion

---

### Phase 6: Beta Preparation (Weeks 11-12)

**Goal:** Polish for beta users

**6.1 Dashboard**

`frontend/src/pages/dashboard.tsx`:
- Connected sources overview
- Memory stats (people, events, etc.)
- Recent prompts queue
- Quick query input

**6.2 Data Export**

`backend/api/v1/export.py`:
- GET /api/v1/export/full → JSON dump of all user data
- Documented schema
- Include evidence chains

**6.3 Error Handling & Polish**

- Sync error recovery
- Rate limiting
- Loading states
- Error messages

---

## New Files to Create

### Database Models

| File | Contents |
|------|----------|
| `backend/db/models/preference.py` | Preference, CoreValue |
| `backend/db/models/decision.py` | Decision, DecisionPattern |
| `backend/db/models/semantic.py` | SemanticKnowledge, KnowledgeDomain |
| `backend/db/models/narrative.py` | AutobiographicalNarrative |
| `backend/db/models/reasoning.py` | ReasoningPattern, CommunicationProfile |

### Services

| File | Purpose |
|------|---------|
| `backend/integrations/google/sync.py` | Google data sync service |
| `backend/services/artifact_processor.py` | RawArtifact processing |
| `backend/services/prompt_queue.py` | Progressive capture prompts |

### Agents

| File | Purpose |
|------|---------|
| `backend/agents/llm_provider.py` | LLM abstraction (cloud + local) |
| `backend/agents/extractors/*.py` | Entity extraction agents |
| `backend/agents/retriever.py` | Query and retrieval |

### API Endpoints

| File | Endpoints |
|------|-----------|
| `backend/api/v1/chat.py` | POST /chat/message |
| `backend/api/v1/export.py` | GET /export/full |
| `backend/api/v1/prompts.py` | GET/POST /prompts |

### Frontend

| File | Purpose |
|------|---------|
| `frontend/src/pages/chat.tsx` | Chat interface |
| `frontend/src/pages/dashboard.tsx` | Main dashboard |
| `frontend/src/components/prompts/*.tsx` | Progressive capture UI |

---

## Files to Modify

| File | Changes |
|------|---------|
| `backend/db/models/event.py` | Add cognitive fields |
| `backend/db/models/relationship.py` | Add interaction tracking |
| `backend/db/models/conversation.py` | Add session fields |
| `backend/db/models/__init__.py` | Export new models |
| `backend/config.py` | Add LLM config options |

---

## Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                     DATA INGESTION                          │
├─────────────────────────────────────────────────────────────┤
│  Google OAuth → Sync Service → RawArtifacts                 │
│                                    │                        │
│                            ┌───────┴───────┐                │
│                            ▼               ▼                │
│                      [Emails]        [Calendar]             │
└─────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                   ENTITY EXTRACTION                         │
├─────────────────────────────────────────────────────────────┤
│  RawArtifacts → LLM Extractors → Structured Entities        │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │ People   │  │ Events   │  │Relations │  │Knowledge │    │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘    │
│       │             │             │             │           │
│       └─────────────┴─────────────┴─────────────┘           │
│                           │                                 │
│                    EvidenceLinks                            │
└─────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                  PROGRESSIVE CAPTURE                        │
├─────────────────────────────────────────────────────────────┤
│  Low Confidence Entities → Prompt Queue → User Confirms     │
│                                                             │
│  "How would you describe your relationship with Sarah?"     │
│  [ Colleague ]  [ Friend ]  [ Manager ]  [ Other ]          │
│                                                             │
│  User Response → Update Confidence → Verified Entity        │
└─────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                    QUERY INTERFACE                          │
├─────────────────────────────────────────────────────────────┤
│  User Query → Retriever → Evidence Assembly → Response      │
│                                                             │
│  "Who is Sarah Chen?"                                       │
│                                                             │
│  → Sarah Chen is your colleague at Acme Corp.               │
│    She's a Product Manager you've met 12 times since 2023.  │
│    [Source: 47 emails, 12 calendar events]                  │
└─────────────────────────────────────────────────────────────┘
```

---

## Parallel Work Streams

### Dependency Graph

```
Schema Models ─────────► Migrations ─────────► Google Sync
                                                   │
                                                   ▼
LLM Abstraction ──────────────────────────► Extractors
                                                   │
                                                   ▼
Frontend Shell ───────────────────────────► API Integration
                                                   │
                                                   ▼
                                            Query Interface
```

### Stream A: Database Models (Week 1-2)
*All independent - can run 8 agents in parallel*

| Work Item | File | Status |
|-----------|------|--------|
| Preference + CoreValue | `backend/db/models/preference.py` | [ ] |
| Decision + DecisionPattern | `backend/db/models/decision.py` | [ ] |
| SemanticKnowledge + KnowledgeDomain | `backend/db/models/semantic.py` | [ ] |
| AutobiographicalNarrative | `backend/db/models/narrative.py` | [ ] |
| ReasoningPattern + CommunicationProfile | `backend/db/models/reasoning.py` | [ ] |
| Enhance Event model | `backend/db/models/event.py` | [ ] |
| Enhance Relationship model | `backend/db/models/relationship.py` | [ ] |
| Enhance Conversation model | `backend/db/models/conversation.py` | [ ] |

---

### Stream B: LLM Infrastructure (Week 1-2)
*Independent of schema - can start immediately*

| Work Item | File | Status |
|-----------|------|--------|
| Abstract LLM interface | `backend/agents/llm_provider.py` | [ ] |
| OpenAI implementation | `backend/agents/providers/openai.py` | [ ] |
| Ollama implementation | `backend/agents/providers/ollama.py` | [ ] |

---

### Stream C: Frontend Shell (Week 1-2)
*Independent of backend - can start immediately*

| Work Item | File | Status |
|-----------|------|--------|
| Chat page layout | `frontend/src/pages/chat.tsx` | [ ] |
| Dashboard layout | `frontend/src/pages/dashboard.tsx` | [ ] |
| Prompt card components | `frontend/src/components/prompts/*.tsx` | [ ] |

---

### Stream D: Google Sync Services (Week 3-4)
*Requires: Schema complete. Can run 4 agents in parallel*

| Work Item | File | Status |
|-----------|------|--------|
| Gmail sync service | `backend/integrations/google/gmail.py` | [ ] |
| Calendar sync service | `backend/integrations/google/calendar.py` | [ ] |
| Contacts sync service | `backend/integrations/google/contacts.py` | [ ] |
| Background job runner | `backend/services/sync_worker.py` | [ ] |

---

### Stream E: Entity Extractors (Week 5-6)
*Requires: LLM layer + RawArtifacts. Can run 4 agents in parallel*

| Work Item | File | Status |
|-----------|------|--------|
| Person extractor | `backend/agents/extractors/person.py` | [ ] |
| Relationship extractor | `backend/agents/extractors/relationship.py` | [ ] |
| Event extractor | `backend/agents/extractors/event.py` | [ ] |
| Fact extractor | `backend/agents/extractors/fact.py` | [ ] |

---

### Stream F: Query & API (Week 7-8)
*Requires: Entities exist*

| Work Item | File | Status |
|-----------|------|--------|
| Retrieval orchestrator | `backend/agents/retriever.py` | [ ] |
| Chat API endpoint | `backend/api/v1/chat.py` | [ ] |
| Prompts API endpoint | `backend/api/v1/prompts.py` | [ ] |
| Export API endpoint | `backend/api/v1/export.py` | [ ] |

---

### Stream G: Progressive Capture (Week 9-10)
*Requires: Query interface working*

| Work Item | File | Status |
|-----------|------|--------|
| Prompt queue system | `backend/services/prompt_queue.py` | [ ] |
| Confidence scoring | `backend/services/confidence.py` | [ ] |
| Prompt UI integration | `frontend/src/pages/dashboard.tsx` | [ ] |

---

## Timeline with Parallelism

```
Week 1-2:  [Model A] [Model B] [Model C] [Model D] [Model E] [LLM] [FE Shell]
              ↓         ↓         ↓         ↓         ↓        ↓        ↓
           └──────────────────────┬───────────────────────────────────────┘
                                  ▼
Week 3-4:           [Gmail] [Calendar] [Contacts] [Jobs]
                       ↓        ↓          ↓        ↓
           └───────────────────┬────────────────────┘
                               ▼
Week 5-6:      [Person] [Relationship] [Event] [Fact]
                  ↓          ↓           ↓       ↓
           └──────────────────┬─────────────────┘
                              ▼
Week 7-8:        [Retriever] [Chat API] [Prompt API] [Export]
                      ↓          ↓           ↓          ↓
           └─────────────────────┬───────────────────────┘
                                 ▼
Week 9-10:         [Prompt Queue] [Confidence] [UI Integration]
                         ↓             ↓              ↓
           └─────────────────────┬────────────────────┘
                                 ▼
Week 11-12:              [Polish & Beta Prep]
```

---

## Immediate Parallel Starts (Week 1)

These 11 items can all begin simultaneously:

**Database Models (5 new files):**
1. `preference.py` - Preference, CoreValue
2. `decision.py` - Decision, DecisionPattern
3. `semantic.py` - SemanticKnowledge, KnowledgeDomain
4. `narrative.py` - AutobiographicalNarrative
5. `reasoning.py` - ReasoningPattern, CommunicationProfile

**Database Enhancements (3 existing files):**
6. `event.py` - Add cognitive fields
7. `relationship.py` - Add interaction tracking
8. `conversation.py` - Add session fields

**LLM Infrastructure (1 file):**
9. `llm_provider.py` - Abstract interface + implementations

**Frontend Shell (2 pages):**
10. `chat.tsx` - Layout with mock data
11. `dashboard.tsx` - Layout with mock data

---

## Success Criteria for Beta

- [ ] All 7 memory layers in schema
- [ ] Google sync working (Gmail, Calendar, Contacts)
- [ ] Entity extraction producing People, Events, Relationships
- [ ] Evidence links intact for all extracted entities
- [ ] Chat interface returns evidence-backed answers
- [ ] Progressive capture prompts appearing
- [ ] JSON export working
- [ ] 5-10 beta users actively querying their data
