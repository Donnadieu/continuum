# Technical Specification

## Continuum
### Cognitive Memory Architecture
**for**
### Personal Identity Infrastructure

**Version 1.0**

*This document specifies a system designed to accumulate, structure, and preserve the complete memory substrate of a human identity — not just what someone knows, but who they are, how they think, what they value, and how they relate to others. The architecture is designed for decades of accumulation and future interface compatibility.*

---

## Contents

1. Vision & Design Principles
2. Cognitive Memory Architecture
3. Memory Layer Specifications
   - 3.1 Episodic Memory
   - 3.2 Semantic Memory
   - 3.3 Relationship Memory
   - 3.4 Preference Memory
   - 3.5 Decision Memory
   - 3.6 Reasoning Pattern Memory
   - 3.7 Working Memory
   - 3.8 Autobiographical Narrative
4. Memory Dynamics
5. Provenance & Evidence System
6. Data Architecture
7. Integration Layer
8. Query & Recall System
9. API Design
10. Security Architecture
11. Infrastructure
12. Development Roadmap
13. Technology Stack
14. Future Interface Compatibility

---

## 1. Vision & Design Principles

### 1.1 Core Vision

Continuum is not a note-taking app, a CRM, or a chatbot with memory. It is a cognitive memory system that accumulates a structured, evidence-backed representation of a human identity over time.

The system models memory the way humans experience it: episodic (what happened), semantic (what I know), relational (who matters to me), preferential (what I value), and procedural (how I think and decide). These layers interact, reinforce each other, and evolve.

The immediate product is an AI that actually knows you. The long-term asset is a portable, durable identity substrate that could persist across decades, platforms, and future interfaces.

### 1.2 Design Principles

#### Evidence-First
Every memory, claim, or inference must trace back to lived evidence or be explicitly labeled as inference. No hallucinated facts. No untraceable claims. This is the foundational invariant.

#### Cognitively Grounded
The architecture mirrors human memory systems. This isn't arbitrary — it ensures the system captures identity the way humans actually construct it, and enables natural recall patterns.

#### Temporally Aware
Memory isn't static. The system models recency, decay, reinforcement, and salience. Recent memories are more accessible; frequently accessed memories are strengthened; dormant memories fade but aren't lost.

#### Interface Agnostic
The memory substrate is independent of how it's accessed. The same data layer supports chat today, voice tomorrow, AR glasses in five years, and brain-computer interfaces eventually. The persona is the asset; interfaces are adapters.

#### User Sovereign
The user owns their memory. Full portability, full export, full deletion. The architecture enables this technically, not just as policy.

### 1.3 What We Are Building

- A system that can answer: 'Who is this person to me?'
- A system that can answer: 'What do I know about X?'
- A system that can answer: 'What happened when...?'
- A system that can answer: 'What did I decide about Y, and why?'
- A system that can answer: 'What do I value? What do I avoid?'
- A system that can answer: 'How do I typically think about problems like this?'
- A system that accumulates these answers over years, with full provenance
- A system that can present this to future interfaces we haven't built yet

---

## 2. Cognitive Memory Architecture

### 2.1 Memory Layer Overview

The system implements seven distinct but interconnected memory layers, modeled after human cognitive architecture:

| Memory Layer | Human Analog | What It Stores |
|--------------|--------------|----------------|
| **Episodic** | Autobiographical events | What happened, when, where, with whom |
| **Semantic** | Facts and knowledge | What I know about topics, domains, concepts |
| **Relationship** | Social knowledge | Who people are, how I know them, trust levels |
| **Preference** | Values and tastes | What I like, dislike, value, avoid |
| **Decision** | Choice history | Decisions made, reasoning, alternatives considered |
| **Reasoning** | Thinking patterns | How I approach problems, argue, weigh trade-offs |
| **Working** | Short-term attention | Current context, recent conversation, active focus |

### 2.2 Memory Interactions

These layers don't exist in isolation. They reference and reinforce each other:

- Episodic memories involve people (Relationship) and reflect values (Preference)
- Decisions reference reasoning patterns and create new episodic memories
- Semantic knowledge is often learned through episodes
- Relationship understanding is built from accumulated episodes
- Working memory draws from all layers to assemble current context

### 2.3 The Autobiographical Narrative

Above the individual memory layers sits the Autobiographical Narrative — a synthesized, coherent story of who the user is. This is not raw data; it is a generated, versioned artifact that represents identity at a point in time.

- Draws from all memory layers
- Updated periodically as new memories accumulate
- Versioned — previous versions preserved
- Can be queried directly: 'Who am I? What matters to me?'

---

## 3. Memory Layer Specifications

### 3.1 Episodic Memory

Stores autobiographical events — what happened, when, where, and with whom. The foundation of personal history.

#### What It Captures

- Discrete events: meetings, conversations, trips, milestones
- Temporal anchoring: when it happened (precise or approximate)
- Spatial context: where it happened (if known)
- Participants: who was involved
- Emotional valence: positive, negative, neutral, significant
- Narrative summary: what happened in natural language

#### Data Model

```sql
episodes (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  occurred_at TIMESTAMP,
  occurred_at_precision ENUM('exact', 'day', 'week', 'month', 'year', 'approximate'),
  location TEXT,
  location_type ENUM('physical', 'virtual', 'unknown'),
  summary TEXT,
  detailed_narrative TEXT,
  emotional_valence ENUM('positive', 'negative', 'neutral', 'mixed'),
  significance_score FLOAT,  -- 0.0 to 1.0
  participant_ids UUID[],  -- References to people
  evidence_ids UUID[],
  tags TEXT[],
  created_at TIMESTAMP,
  last_accessed_at TIMESTAMP,
  access_count INT DEFAULT 0
)
```

#### Episode Types

- **meeting** — Calendar events, scheduled interactions
- **conversation** — Email threads, messages, calls
- **milestone** — Life events: graduation, job change, birth, death
- **experience** — Trips, activities, memorable moments
- **observation** — Something witnessed or learned
- **realization** — Insight, epiphany, understanding gained

#### Sources

- Calendar events → meetings
- Email threads → conversations
- User input → milestones, experiences, realizations
- Photos with metadata → experiences (future)
- Location history → experiences (future)

---

### 3.2 Semantic Memory

Stores factual knowledge — what the user knows about the world, independent of when they learned it.

#### What It Captures

- Facts about topics, domains, concepts
- Learned information (not tied to specific episodes)
- Domain expertise and knowledge areas
- Beliefs about how the world works

#### Data Model

```sql
semantic_knowledge (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  domain TEXT,  -- e.g., 'technology', 'finance', 'cooking'
  topic TEXT,  -- e.g., 'machine learning', 'options trading', 'Italian cuisine'
  fact TEXT,  -- The actual knowledge claim
  fact_type ENUM('definition', 'relationship', 'procedure', 'belief', 'opinion'),
  confidence FLOAT,
  source_type ENUM('learned', 'inferred', 'stated', 'corrected'),
  evidence_ids UUID[],
  related_knowledge_ids UUID[],
  created_at TIMESTAMP,
  last_reinforced_at TIMESTAMP,
  reinforcement_count INT DEFAULT 0
)
```

#### Knowledge Types

- **definition** — 'X is...' or 'X means...'
- **relationship** — 'X relates to Y because...'
- **procedure** — 'To do X, you...' (how-to knowledge)
- **belief** — 'I believe X because...' (worldview)
- **opinion** — 'I think X is...' (evaluative)

#### Domain Modeling

```sql
knowledge_domains (
  id UUID PRIMARY KEY,
  user_id UUID,
  domain_name TEXT,
  expertise_level ENUM('novice', 'familiar', 'competent', 'proficient', 'expert'),
  knowledge_count INT,
  last_activity TIMESTAMP
)
```

#### Sources

- Email content analysis → inferred expertise
- Documents authored → domain knowledge
- Explicit user statements → stated knowledge
- Conversation patterns → inferred knowledge areas

---

### 3.3 Relationship Memory

Stores knowledge about people — who they are, how the user knows them, and the nature of the relationship.

#### What It Captures

- Identity: name, contact info, photo, role
- Relationship type: family, friend, colleague, acquaintance
- Relationship history: how they met, shared experiences
- Trust level: how much the user trusts this person
- Interaction patterns: frequency, recency, typical context
- Emotional valence: positive, complicated, neutral, negative

#### Person Model

```sql
people (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  canonical_name TEXT,
  aliases TEXT[],
  emails TEXT[],
  phones TEXT[],
  photo_url TEXT,
  current_company TEXT,
  current_title TEXT,
  location TEXT,
  merge_status ENUM('canonical', 'merged', 'suggested_duplicate'),
  created_at TIMESTAMP,
  updated_at TIMESTAMP
)
```

#### Relationship Model

```sql
relationships (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  person_id UUID REFERENCES people,
  relationship_type ENUM('family', 'friend', 'close_colleague', 'colleague', 'professional_contact', 'acquaintance', 'historical'),
  relationship_subtype TEXT,  -- e.g., 'spouse', 'sibling', 'manager', 'mentor'
  trust_level ENUM('high', 'medium', 'low', 'unknown'),
  emotional_valence ENUM('positive', 'complicated', 'neutral', 'negative'),
  how_met TEXT,  -- Narrative of first meeting
  how_met_episode_id UUID,  -- Link to episodic memory
  first_interaction_date DATE,
  last_interaction_date DATE,
  interaction_count INT,
  interaction_frequency ENUM('daily', 'weekly', 'monthly', 'quarterly', 'yearly', 'rarely'),
  shared_contexts TEXT[],  -- e.g., 'work', 'family', 'hobby'
  confidence FLOAT,
  evidence_ids UUID[],
  is_verified BOOLEAN DEFAULT FALSE
)
```

#### Person Facts

```sql
person_facts (
  id UUID PRIMARY KEY,
  person_id UUID REFERENCES people,
  fact_type TEXT,  -- e.g., 'birthday', 'spouse_name', 'hobby', 'allergy'
  fact_value TEXT,
  confidence FLOAT,
  evidence_ids UUID[],
  is_verified BOOLEAN DEFAULT FALSE
)
```

#### Sources

- Email sender/recipient analysis → people, interaction frequency
- Calendar attendees → people, shared contexts
- Contact imports → identity facts
- Email content → relationship signals, person facts
- User input → relationship type, trust level, how_met

---

### 3.4 Preference Memory

Stores what the user likes, dislikes, values, and avoids. The foundation of personalization and value alignment.

#### What It Captures

- Likes: things the user enjoys, prefers, gravitates toward
- Dislikes: things the user avoids, rejects, is annoyed by
- Values: principles that guide decisions
- Goals: what the user is working toward
- Constraints: limitations the user operates within

#### Data Model

```sql
preferences (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  preference_type ENUM('like', 'dislike', 'value', 'goal', 'constraint', 'habit'),
  category TEXT,  -- e.g., 'food', 'communication', 'work', 'travel'
  subject TEXT,  -- What the preference is about
  description TEXT,  -- Natural language description
  strength ENUM('strong', 'moderate', 'mild'),
  confidence FLOAT,
  source_type ENUM('stated', 'inferred', 'observed'),
  evidence_ids UUID[],
  is_verified BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP,
  last_reinforced_at TIMESTAMP,
  reinforcement_count INT DEFAULT 0
)
```

#### Values Model

```sql
core_values (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  value_name TEXT,  -- e.g., 'honesty', 'family', 'achievement', 'autonomy'
  description TEXT,
  priority_rank INT,
  evidence_ids UUID[],
  derived_from_decisions UUID[],  -- Links to decision memory
  confidence FLOAT
)
```

#### Sources

- Explicit statements → 'I love...', 'I hate...', 'I value...'
- Decision patterns → inferred values
- Calendar patterns → priorities (what gets time)
- Communication style → preferences
- Corrections and feedback → refined preferences

---

### 3.5 Decision Memory

Stores decisions made, the reasoning behind them, alternatives considered, and outcomes. Critical for understanding how the user thinks and for maintaining consistency.

#### What It Captures

- The decision itself: what was decided
- Context: what prompted the decision
- Alternatives: what other options were considered
- Reasoning: why this choice was made
- Values involved: what principles guided the decision
- Outcome: what happened as a result (if known)
- Evaluation: was it a good decision in retrospect?

#### Data Model

```sql
decisions (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  decision_date DATE,
  domain TEXT,  -- e.g., 'career', 'financial', 'relationship', 'health'
  summary TEXT,  -- Brief description of the decision
  context TEXT,  -- What prompted this decision
  decision_made TEXT,  -- The actual choice
  alternatives_considered JSONB,  -- Array of {option, pros, cons}
  reasoning TEXT,  -- Why this choice
  values_involved UUID[],  -- Links to core_values
  people_involved UUID[],  -- Links to people
  outcome TEXT,
  outcome_evaluation ENUM('positive', 'neutral', 'negative', 'unknown'),
  lessons_learned TEXT,
  significance ENUM('major', 'moderate', 'minor'),
  evidence_ids UUID[],
  related_episode_id UUID,  -- Link to episodic memory
  confidence FLOAT,
  is_verified BOOLEAN DEFAULT FALSE
)
```

#### Decision Patterns

```sql
decision_patterns (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  domain TEXT,
  pattern_description TEXT,  -- e.g., 'Tends to prioritize speed over thoroughness'
  supporting_decisions UUID[],
  confidence FLOAT,
  created_at TIMESTAMP
)
```

#### Sources

- Email threads with decision language → inferred decisions
- Calendar changes → decisions about time/priorities
- User input → explicit decision logging
- Progressive capture prompts → decision elicitation

---

### 3.6 Reasoning Pattern Memory

Stores how the user thinks, argues, and approaches problems. This is meta-cognitive — it's about the process of thinking, not the content.

#### What It Captures

- Argumentation style: how the user builds arguments
- Problem-solving approach: systematic vs. intuitive, fast vs. deliberate
- Risk tolerance: cautious vs. bold
- Information needs: what the user wants to know before deciding
- Cognitive biases: patterns of systematic error (handled carefully)
- Communication style: formal vs. casual, direct vs. diplomatic

#### Data Model

```sql
reasoning_patterns (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  pattern_type ENUM('argumentation', 'problem_solving', 'risk_assessment', 'information_seeking', 'communication'),
  pattern_name TEXT,
  description TEXT,
  examples TEXT[],  -- Concrete examples from evidence
  counter_examples TEXT[],  -- Cases where pattern didn't hold
  confidence FLOAT,
  evidence_ids UUID[],
  derived_from_decisions UUID[],
  created_at TIMESTAMP,
  last_updated TIMESTAMP
)
```

#### Communication Style Profile

```sql
communication_profile (
  user_id UUID PRIMARY KEY,
  formality_level ENUM('very_formal', 'formal', 'neutral', 'casual', 'very_casual'),
  directness ENUM('very_direct', 'direct', 'balanced', 'diplomatic', 'very_diplomatic'),
  detail_preference ENUM('exhaustive', 'detailed', 'balanced', 'concise', 'minimal'),
  tone TEXT[],  -- e.g., ['warm', 'professional', 'humorous']
  vocabulary_level ENUM('simple', 'standard', 'advanced', 'technical'),
  evidence_ids UUID[],
  confidence FLOAT
)
```

#### Sources

- Email writing patterns → communication style
- Decision history → problem-solving approach, risk tolerance
- Argument structures in writing → argumentation style
- Questions asked → information-seeking patterns

---

### 3.7 Working Memory

Stores current context, recent interactions, and active attention. This is the short-term layer that enables coherent conversation and task continuity.

#### What It Captures

- Current session context: what's being discussed now
- Recent conversation history: last N exchanges
- Active entities: people, topics, projects currently in focus
- Pending questions: things the user asked that aren't fully resolved
- Temporary state: information relevant only to current task

#### Data Model

```sql
sessions (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  started_at TIMESTAMP,
  last_activity_at TIMESTAMP,
  status ENUM('active', 'idle', 'closed'),
  interface_type TEXT,  -- 'web', 'mobile', 'voice', 'api'
  context_summary TEXT  -- LLM-generated summary of session so far
)

working_memory (
  id UUID PRIMARY KEY,
  session_id UUID REFERENCES sessions,
  memory_type ENUM('entity_focus', 'topic_focus', 'pending_question', 'temp_fact', 'user_intent'),
  content JSONB,
  relevance_score FLOAT,
  created_at TIMESTAMP,
  expires_at TIMESTAMP  -- Working memory items can expire
)

conversation_turns (
  id UUID PRIMARY KEY,
  session_id UUID REFERENCES sessions,
  turn_number INT,
  role ENUM('user', 'assistant'),
  content TEXT,
  entities_mentioned UUID[],
  intent_detected TEXT,
  created_at TIMESTAMP
)
```

#### Working Memory → Long-Term Consolidation

Important information from working memory gets consolidated to long-term stores:

- New facts about people → Relationship Memory
- Decisions discussed → Decision Memory
- Preferences expressed → Preference Memory
- Events mentioned → Episodic Memory

Consolidation runs at session end and periodically during long sessions.

---

### 3.8 Autobiographical Narrative

A synthesized, coherent representation of the user's identity — who they are as a person. Generated from all memory layers, versioned over time.

#### What It Contains

- Identity summary: 'Who am I?' in natural language
- Life chapters: major periods and transitions
- Key relationships: most important people
- Core values: what matters most
- Defining experiences: formative episodes
- Current focus: what the user is working on now
- Aspirations: where the user is headed

#### Data Model

```sql
autobiographical_narratives (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  version INT,
  generated_at TIMESTAMP,
  identity_summary TEXT,
  life_chapters JSONB,  -- Array of {title, period, summary, key_episodes[]}
  key_relationships JSONB,  -- Array of {person_id, relationship_summary}
  core_values JSONB,  -- Array of {value, description, evidence_summary}
  defining_experiences JSONB,  -- Array of {episode_id, why_defining}
  current_focus TEXT,
  aspirations TEXT,
  source_memory_ids JSONB,  -- All memory IDs that contributed
  is_current BOOLEAN DEFAULT TRUE
)
```

#### Generation Process

- Collect high-significance episodes
- Identify key relationships by interaction + stated importance
- Extract values from preferences and decision patterns
- Identify life chapters from temporal clustering of episodes
- Synthesize narrative using LLM with structured prompt
- Version and store; mark previous as non-current

#### Update Triggers

- Significant new episode added
- Major decision recorded
- User explicitly requests update
- Periodic refresh (e.g., monthly)

The Autobiographical Narrative is the closest representation to 'who this person is' — the artifact that could, in principle, be used to reconstruct or continue an identity. It is the crown jewel of the memory system.

---

## 4. Memory Dynamics

### 4.1 Temporal Model

Memory isn't static. The system models how memories change over time.

#### Recency

- Recent memories are more accessible (higher retrieval weight)
- Recency decays logarithmically over time

```
recency_weight = 1 / (1 + log(days_since_access + 1))
```

#### Reinforcement

- Memories accessed frequently become stronger
- Each access increments reinforcement_count and updates last_accessed_at
- Reinforced memories resist decay

```
reinforcement_weight = log(access_count + 1)
```

#### Salience

- Some memories are inherently more significant
- Salience is set at creation and can be adjusted
- High-salience memories (milestones, major decisions) persist strongly

#### Combined Retrieval Score

```
retrieval_score = (salience * 0.4) + (reinforcement_weight * 0.3) + (recency_weight * 0.3)
```

### 4.2 Memory Consolidation

Information moves from Working Memory to Long-Term stores through consolidation.

#### Consolidation Triggers

- Session end: all working memory reviewed for consolidation
- Explicit save: user marks something as important
- Significance threshold: automatically consolidate high-value information

#### Consolidation Process

- Extract candidate facts/events from working memory
- Match against existing long-term memories
- If new: create new memory record with evidence links
- If reinforcing: update existing record, increment reinforcement
- If contradicting: flag for user resolution

### 4.3 Memory Decay

Memories that are never accessed gradually become less retrievable (but are never deleted).

- Decay affects retrieval ranking, not storage
- Any access resets/reduces decay
- Verified memories decay slower than inferred
- High-salience memories decay slower

### 4.4 Cross-Layer References

Memories reference each other across layers:

- Episodes reference People (participants)
- Decisions reference Episodes (context), Values (reasoning), People (involved)
- Relationship memories link to Episodes (how_met, interactions)
- Semantic knowledge can link to Episodes (when learned)
- Preferences can link to Decisions (where expressed)

These links are stored as foreign keys and enable graph traversal for rich recall.

---

## 5. Provenance & Evidence System

**Core Invariant:** Every claim about a person's identity, relationships, preferences, or history must be traceable to lived evidence or explicitly labeled inference.

### 5.1 Evidence Model

```sql
evidence (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  source_type ENUM('email', 'calendar', 'document', 'contact', 'message', 'user_input', 'photo', 'social'),
  source_integration TEXT,  -- e.g., 'google', 'microsoft', 'linkedin'
  source_id TEXT,  -- External ID from source system
  object_store_ref TEXT,  -- Path to raw data in object store
  extracted_text TEXT,  -- Relevant text content
  occurred_at TIMESTAMP,  -- When the source event occurred
  ingested_at TIMESTAMP,  -- When we processed it
  metadata JSONB
)
```

### 5.2 Claim Model

Claims are atomic assertions derived from evidence. Every fact in the system is a claim.

```sql
claims (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users,
  claim_type ENUM('fact', 'relationship', 'preference', 'event', 'decision', 'pattern'),
  subject_type TEXT,  -- What entity this claim is about
  subject_id UUID,  -- ID of that entity
  claim_text TEXT,  -- Natural language statement
  confidence FLOAT,
  verification_status ENUM('inferred', 'suggested', 'verified', 'rejected', 'corrected'),
  evidence_ids UUID[],
  inference_chain TEXT,  -- If inferred, how was it derived
  created_at TIMESTAMP,
  verified_at TIMESTAMP,
  verified_by ENUM('user', 'system')
)
```

### 5.3 Evidence Chain

Every derived fact maintains a complete chain:

```
Memory Record → Claim[] → Evidence[] → Raw Data (Object Store)
```

- A memory record (episode, person, preference, etc.) has one or more supporting claims
- Each claim has one or more evidence records
- Each evidence record links to immutable raw data

### 5.4 Confidence Scoring

#### Base Confidence by Source Type

| Source Type | Base Confidence |
|-------------|-----------------|
| User explicit input | 0.95 |
| Direct statement in email/message | 0.85 |
| Calendar event | 0.80 |
| Contact record | 0.75 |
| Inferred from content | 0.50 - 0.70 |
| Inferred from patterns | 0.40 - 0.60 |

#### Confidence Aggregation

When multiple evidence sources support a claim:

```
combined = 1 - ∏(1 - individual_confidence)
```

Capped at 0.95 for inferred claims. Only user verification reaches 1.0.

### 5.5 Verification Workflow

- **Inferred:** System-derived, not yet shown to user
- **Suggested:** Low confidence, presented to user for confirmation
- **Verified:** User confirmed correct
- **Rejected:** User marked incorrect
- **Corrected:** User provided alternative, linked to original

---

## 6. Data Architecture

### 6.1 Storage Layers

#### Object Store (Immutable Evidence)

- S3-compatible storage (AWS S3 or MinIO)
- Stores raw source data: emails, documents, photos
- Immutable: never modified after write
- Versioned by ingestion timestamp
- Encrypted at rest (AES-256)

#### Relational Database (Structured Memory)

- PostgreSQL 15+
- All memory layer tables
- Evidence and claim records
- User accounts and permissions
- Full audit trail

#### Vector Database (Semantic Index)

- pgvector extension (MVP) or Pinecone (scale)
- Embeddings for semantic search
- Never authoritative — always resolves to relational records

#### Cache Layer

- Redis for session state and hot data
- Working memory lives here during active sessions
- Query result caching

### 6.2 Schema Overview

Core tables organized by memory layer:

- **users, sessions** — Account and session management
- **episodes, episode_participants** — Episodic Memory
- **semantic_knowledge, knowledge_domains** — Semantic Memory
- **people, relationships, person_facts** — Relationship Memory
- **preferences, core_values** — Preference Memory
- **decisions, decision_patterns** — Decision Memory
- **reasoning_patterns, communication_profile** — Reasoning Memory
- **working_memory, conversation_turns** — Working Memory
- **autobiographical_narratives** — Narrative layer
- **evidence, claims** — Provenance system

### 6.3 Data Isolation

- Row-level security on all tables (user_id)
- No cross-user queries possible
- API enforces tenant isolation
- Encryption keys per user

---

## 7. Integration Layer

### 7.1 Supported Integrations (MVP)

#### Google Workspace

- **Gmail:** Emails → Evidence, Episodes (conversations), People, Relationship signals
- **Calendar:** Events → Episodes (meetings), People (attendees)
- **Contacts:** Contact records → People, Person Facts
- **Drive:** Documents → Evidence, Semantic Knowledge

#### Microsoft 365

- **Outlook Mail:** Same as Gmail
- **Outlook Calendar:** Same as Google Calendar
- **OneDrive:** Same as Drive

#### LinkedIn

- **Connections:** Professional network → People, Relationships
- Note: API limitations may require data export upload

### 7.2 Integration Architecture

#### OAuth Flow

- User initiates connection
- Redirect to provider authorization
- User grants scoped permissions
- Backend receives tokens, encrypts, stores
- Initial sync job queued

#### Sync Process

- **Initial sync:** Full historical pull (rate-limited)
- **Incremental sync:** Webhook or polling for changes
- Each source item → Evidence record → Extraction pipeline

#### Extraction Pipeline

```
Raw Data → Evidence → Entity Extraction → Memory Records → Claims
```

- Named Entity Recognition for people, organizations, dates
- Relationship signal extraction
- Event detection and classification
- Preference and decision language detection

### 7.3 Progressive Capture

Beyond integrations, the system actively elicits memories from the user:

- **Onboarding questions:** Basic life structure, key people
- **Periodic prompts:** 'Tell me about a significant decision you made recently'
- **Gap-filling:** 'I see you mention Sarah often — how do you know her?'
- **Milestone detection:** 'It looks like you changed jobs — what prompted that?'

---

## 8. Query & Recall System

### 8.1 Query Types

The system handles different recall patterns:

| Query Type | Example | Primary Memory Layer |
|------------|---------|---------------------|
| Person Recall | 'Who is Sarah Chen?' | Relationship Memory |
| Episode Recall | 'What happened at the Denver conference?' | Episodic Memory |
| Knowledge Recall | 'What do I know about options trading?' | Semantic Memory |
| Preference Recall | 'What kind of restaurants do I like?' | Preference Memory |
| Decision Recall | 'Why did I turn down that job offer?' | Decision Memory |
| Pattern Recall | 'How do I usually approach negotiations?' | Reasoning Memory |
| Identity Recall | 'Who am I? What matters to me?' | Autobiographical Narrative |

### 8.2 Retrieval Pipeline

1. **Query Understanding:** Classify intent, extract entities
2. **Memory Layer Selection:** Route to appropriate layer(s)
3. **Structured Query:** Search relational DB for matches
4. **Semantic Search:** Vector similarity for fuzzy matching
5. **Cross-Reference:** Follow links to related memories
6. **Ranking:** Apply recency, reinforcement, salience weights
7. **Evidence Assembly:** Gather supporting evidence for top results
8. **Response Generation:** Synthesize answer with citations

### 8.3 Response Format

```json
{
  "answer": "string",
  "confidence": "float",
  "memory_sources": [
    { "layer": "string", "record_id": "uuid", "relevance": "float" }
  ],
  "citations": [
    { "claim": "string", "evidence_summary": "string", "source": "string", "date": "date" }
  ],
  "follow_ups": ["string"]  // Suggested follow-up questions
}
```

### 8.4 Uncertainty Handling

- **High confidence (>0.8):** State directly
- **Medium confidence (0.5-0.8):** 'Based on [evidence], it appears that...'
- **Low confidence (<0.5):** 'I'm not certain, but...' with evidence
- **No information:** 'I don't have information about that. Would you like to tell me?'

---

## 9. API Design

### 9.1 Core Endpoints

#### Authentication

```
POST /auth/login
POST /auth/refresh
POST /auth/logout
```

#### Memory Query

```
POST /query
```

Natural language query against all memory layers.

- **Request:** `{ query: string, context?: object }`
- **Response:** `{ answer, confidence, memory_sources[], citations[], follow_ups[] }`

#### Memory by Layer

```
GET  /memory/episodes
GET  /memory/episodes/{id}
POST /memory/episodes  -- Create episode from user input
```

Similar pattern for: `/memory/people`, `/memory/relationships`, `/memory/preferences`, `/memory/decisions`, `/memory/knowledge`

#### People

```
GET  /people
GET  /people/{id}
POST /people/{id}/verify
POST /people/merge
```

#### Integrations

```
GET  /integrations
POST /integrations/{provider}/connect
DELETE /integrations/{id}
POST /integrations/{id}/sync
```

#### Evidence & Provenance

```
GET /evidence/{id}
GET /claims?subject_id={id}
POST /claims/{id}/verify
```

#### Narrative

```
GET /narrative  -- Current autobiographical narrative
GET /narrative/versions
POST /narrative/regenerate
```

### 9.2 Webhooks

- `integration.sync.completed`
- `memory.consolidated`
- `narrative.updated`
- `claim.needs_verification`

---

## 10. Security Architecture

### 10.1 Authentication

- JWT with short-lived access tokens (15 min)
- Refresh token rotation
- MFA (email/TOTP)
- Session revocation capability

### 10.2 Encryption

- TLS 1.3 in transit
- AES-256 at rest for object store
- Column-level encryption for PII in database
- Per-user encryption keys (future)

### 10.3 Access Control

- Row-level security enforced at database level
- API layer validates user_id on every request
- No admin access to user memory content
- Audit logging for all data access

### 10.4 Data Sovereignty

- User can export all data (structured JSON + raw files)
- User can delete all data (hard delete, not soft)
- No data sharing between users
- Compliance: GDPR, CCPA ready

---

## 11. Infrastructure

### 11.1 MVP Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│                   (React + Vite + Tailwind)                  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                        API Layer                             │
│                    (FastAPI + Python)                        │
└─────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   PostgreSQL    │  │     Redis       │  │   Object Store  │
│   + pgvector    │  │   (Sessions)    │  │   (S3/MinIO)    │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

### 11.2 Hosting (MVP)

- **Supabase** for PostgreSQL + Auth + Storage
- **Vercel** or **Railway** for API
- **Vercel** for Frontend
- **Redis Cloud** for sessions

### 11.3 Background Jobs

- **Celery** or **ARQ** for async task processing
- Integration syncs
- Memory consolidation
- Narrative generation
- Embedding computation

---

## 12. Development Roadmap

### Phase 1: Foundation (Weeks 1-4)

- User auth and session management
- Core database schema
- Basic evidence storage
- Google integration (Gmail, Calendar)
- Entity extraction pipeline
- Simple query interface

### Phase 2: Memory Layers (Weeks 5-8)

- Episodic Memory with episodes from calendar/email
- Relationship Memory with people extraction
- Preference Memory with explicit capture
- Evidence chain implementation
- Confidence scoring

### Phase 3: Intelligence (Weeks 9-12)

- Semantic search with embeddings
- Cross-layer linking
- Memory dynamics (recency, reinforcement)
- Consolidation pipeline
- Improved entity resolution

### Phase 4: Narrative (Weeks 13-16)

- Decision Memory
- Reasoning Pattern Memory
- Autobiographical Narrative generation
- Progressive capture prompts
- User verification workflows

### Phase 5: Polish (Weeks 17-20)

- Microsoft 365 integration
- Mobile-responsive UI
- Export/delete functionality
- Performance optimization
- Security hardening

---

## 13. Technology Stack

### Backend

- **Python 3.11+**
- **FastAPI** — API framework
- **SQLAlchemy 2.0** — ORM (async)
- **Pydantic** — Data validation
- **Celery/ARQ** — Background jobs
- **OpenAI API** — LLM for extraction and generation

### Database

- **PostgreSQL 15+** — Primary data store
- **pgvector** — Vector embeddings
- **Redis** — Session cache, job queue

### Frontend

- **React 18** — UI framework
- **Vite** — Build tool
- **Tailwind CSS** — Styling
- **shadcn/ui** — Component library
- **TanStack Query** — Data fetching

### Infrastructure

- **Supabase** — Database + Auth + Storage (MVP)
- **Vercel/Railway** — API hosting
- **GitHub Actions** — CI/CD

---

## 14. Future Interface Compatibility

The architecture is designed to support interfaces beyond current chat:

### Voice Interface

- Same query/response API
- Working Memory enables conversation continuity
- Add speech-to-text and text-to-speech adapters

### Mobile App

- Native wrapper around web interface (MVP)
- Background sync when on WiFi
- Push notifications for verification prompts

### AR/VR

- Memory retrieval API works unchanged
- Add spatial context to episodes
- People recognition → relationship recall

### Brain-Computer Interface (Speculative)

- Memory substrate is the data layer
- Interface becomes direct neural I/O
- Autobiographical Narrative as identity seed

The principle: **The persona is the asset; interfaces are adapters.**

---

*End of Technical Specification*
