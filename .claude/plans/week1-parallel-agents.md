# Week 1: Parallel Agent Execution Plan

## Overview

Launch 7 independent agents to build the cognitive memory schema foundation. All agents work in the same worktree with file-level isolation.

**Epic:** cognitive-memory-schema
**Worktree:** `../epic-cognitive-memory`
**Branch:** `epic/cognitive-memory`

---

## Pre-Launch Checklist

```bash
# 1. Ensure main is up to date
git checkout main
git pull origin main

# 2. Create worktree with branch
git worktree add ../epic-cognitive-memory -b epic/cognitive-memory

# 3. Push branch to remote
cd ../epic-cognitive-memory
git push -u origin epic/cognitive-memory

# 4. Verify worktree
git worktree list
```

---

## Agent Assignments

### Agent 1: Preference Memory Models

**Scope:** Create preference and core values tables

**Files:**
- `backend/db/models/preference.py` (NEW)

**Deliverables:**
```python
class Preference(Base):
    """User preferences - likes, dislikes, habits."""
    id: UUID
    user_id: UUID (FK)
    preference_type: str  # like, dislike, value, habit, aversion
    category: str         # food, communication, work, leisure, relationships
    subject: str          # what the preference is about
    description: str      # detailed description
    strength: str         # strong, moderate, mild
    confidence: float     # 0.0-1.0
    source_type: str      # stated, inferred, observed
    is_verified: bool     # user confirmed
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime
    access_count: int

class CoreValue(Base):
    """User's core values and priorities."""
    id: UUID
    user_id: UUID (FK)
    value_name: str       # honesty, family, achievement, creativity
    description: str
    priority_rank: int    # 1 = highest priority
    confidence: float
    source_type: str
    is_verified: bool
    supporting_evidence: list  # evidence_link IDs
    created_at: datetime
    updated_at: datetime
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the Preference memory layer models following the Technical Spec.

1. Read existing models for patterns:
   - backend/db/models/entity.py (base patterns)
   - backend/db/models/raw_artifact.py (provenance patterns)

2. Create backend/db/models/preference.py with:
   - Preference model (likes, dislikes, habits)
   - CoreValue model (user's core values)
   - All fields from Technical Spec
   - Proper relationships to User, EvidenceLink
   - Confidence scoring and source attribution

3. Update backend/db/models/__init__.py to export new models

4. Commit: "Add Preference memory layer models"
```

---

### Agent 2: Decision Memory Models

**Scope:** Create decision tracking tables

**Files:**
- `backend/db/models/decision.py` (NEW)

**Deliverables:**
```python
class Decision(Base):
    """Records of user decisions with context and reasoning."""
    id: UUID
    user_id: UUID (FK)
    decision_date: datetime
    domain: str           # career, financial, personal, health, relationships
    summary: str          # brief description
    context: str          # situation that led to decision
    decision_made: str    # what was decided
    alternatives_considered: dict  # JSONB
    reasoning: str        # why this was chosen
    outcome: str          # what happened
    outcome_evaluation: str  # positive, negative, neutral, mixed
    lessons_learned: str
    significance: str     # major, moderate, minor
    confidence: float
    source_type: str
    is_verified: bool
    created_at: datetime
    updated_at: datetime

class DecisionPattern(Base):
    """Patterns identified across multiple decisions."""
    id: UUID
    user_id: UUID (FK)
    domain: str
    pattern_name: str
    pattern_description: str
    supporting_decision_ids: list  # UUID[]
    confidence: float
    first_observed: datetime
    last_observed: datetime
    occurrence_count: int
    created_at: datetime
    updated_at: datetime
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the Decision memory layer models following the Technical Spec.

1. Read existing models for patterns:
   - backend/db/models/entity.py (base patterns)
   - backend/db/models/event.py (datetime patterns)

2. Create backend/db/models/decision.py with:
   - Decision model (individual decisions)
   - DecisionPattern model (patterns across decisions)
   - JSONB for alternatives_considered
   - Proper relationships to User

3. Update backend/db/models/__init__.py to export new models

4. Commit: "Add Decision memory layer models"
```

---

### Agent 3: Semantic Knowledge Models

**Scope:** Create semantic memory tables for facts and knowledge domains

**Files:**
- `backend/db/models/semantic.py` (NEW)

**Deliverables:**
```python
class SemanticKnowledge(Base):
    """Facts and knowledge the user possesses."""
    id: UUID
    user_id: UUID (FK)
    domain: str           # technology, finance, cooking, music, etc.
    topic: str            # specific topic within domain
    fact: str             # the knowledge statement
    fact_type: str        # definition, relationship, procedure, rule
    confidence: float
    source_type: str      # learned, inferred, stated, extracted
    is_verified: bool
    related_knowledge_ids: list  # UUID[]
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime
    access_count: int

class KnowledgeDomain(Base):
    """Aggregated view of user expertise in a domain."""
    id: UUID
    user_id: UUID (FK)
    domain_name: str
    description: str
    expertise_level: str  # novice, familiar, proficient, expert
    knowledge_count: int
    first_learned: datetime
    last_updated: datetime
    confidence: float
    created_at: datetime
    updated_at: datetime
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the Semantic memory layer models following the Technical Spec.

1. Read existing models for patterns:
   - backend/db/models/entity.py
   - backend/db/models/raw_artifact.py

2. Create backend/db/models/semantic.py with:
   - SemanticKnowledge model (individual facts)
   - KnowledgeDomain model (expertise areas)
   - Self-referential relationships for related knowledge
   - Temporal dynamics (access tracking)

3. Update backend/db/models/__init__.py to export new models

4. Commit: "Add Semantic memory layer models"
```

---

### Agent 4: Autobiographical Narrative Model

**Scope:** Create narrative synthesis table

**Files:**
- `backend/db/models/narrative.py` (NEW)

**Deliverables:**
```python
class AutobiographicalNarrative(Base):
    """Synthesized identity narrative from all memory layers."""
    id: UUID
    user_id: UUID (FK)
    version: int          # increments with each update
    identity_summary: str # "Who am I?" synthesis
    life_chapters: dict   # JSONB - major life periods
    key_relationships: dict  # JSONB - important people
    core_values: dict     # JSONB - derived from CoreValue
    defining_experiences: dict  # JSONB - formative events
    current_focus: str    # what user is focused on now
    aspirations: str      # future goals
    challenges: str       # current struggles
    is_current: bool      # most recent version
    generated_at: datetime
    source_data_cutoff: datetime  # data up to this point
    confidence: float
    created_at: datetime
    updated_at: datetime

class NarrativeChapter(Base):
    """Individual life chapter within narrative."""
    id: UUID
    narrative_id: UUID (FK)
    user_id: UUID (FK)
    chapter_name: str
    time_period: str      # e.g., "2020-2023"
    start_date: datetime
    end_date: datetime    # nullable for current
    summary: str
    key_events: list      # event IDs
    key_people: list      # person IDs
    themes: list          # text[]
    lessons: str
    order_index: int
    created_at: datetime
    updated_at: datetime
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the Autobiographical Narrative models following the Technical Spec.

1. Read existing models for patterns:
   - backend/db/models/entity.py
   - backend/db/models/event.py

2. Create backend/db/models/narrative.py with:
   - AutobiographicalNarrative model (identity synthesis)
   - NarrativeChapter model (life periods)
   - JSONB for complex nested data
   - Version tracking for narrative updates
   - Relationships to Person, Event

3. Update backend/db/models/__init__.py to export new models

4. Commit: "Add Autobiographical Narrative models"
```

---

### Agent 5: Reasoning Pattern Models

**Scope:** Create reasoning and communication profile tables

**Files:**
- `backend/db/models/reasoning.py` (NEW)

**Deliverables:**
```python
class ReasoningPattern(Base):
    """Patterns in how user thinks and solves problems."""
    id: UUID
    user_id: UUID (FK)
    pattern_type: str     # argumentation, problem_solving, risk_assessment
    pattern_name: str
    description: str
    examples: list        # text[] - example instances
    counter_examples: list  # text[] - exceptions
    confidence: float
    source_type: str
    is_verified: bool
    first_observed: datetime
    last_observed: datetime
    occurrence_count: int
    created_at: datetime
    updated_at: datetime

class CommunicationProfile(Base):
    """User's communication style and preferences."""
    id: UUID
    user_id: UUID (FK)
    formality_level: str  # formal, casual, adaptive
    directness: str       # direct, diplomatic, balanced
    detail_preference: str  # high_detail, summary, context_dependent
    tone: list            # text[] - warm, professional, analytical
    vocabulary_level: str # simple, moderate, advanced, technical
    preferred_channels: list  # text[] - email, chat, call
    response_speed: str   # quick, thoughtful, varies
    confidence: float
    is_verified: bool
    created_at: datetime
    updated_at: datetime
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the Reasoning Pattern models following the Technical Spec.

1. Read existing models for patterns:
   - backend/db/models/entity.py
   - backend/db/models/conversation.py

2. Create backend/db/models/reasoning.py with:
   - ReasoningPattern model (thinking patterns)
   - CommunicationProfile model (communication style)
   - Array fields for examples and preferences
   - Temporal tracking for pattern observation

3. Update backend/db/models/__init__.py to export new models

4. Commit: "Add Reasoning Pattern models"
```

---

### Agent 6: LLM Abstraction Layer

**Scope:** Create LLM provider abstraction for cloud + local support

**Files:**
- `backend/agents/__init__.py` (NEW directory init)
- `backend/agents/llm_provider.py` (NEW)
- `backend/agents/providers/__init__.py` (NEW)
- `backend/agents/providers/openai.py` (NEW)
- `backend/agents/providers/ollama.py` (NEW)

**Deliverables:**
```python
# llm_provider.py
from abc import ABC, abstractmethod
from typing import List, Dict, Any, AsyncIterator

class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion."""
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Generate embeddings."""
        pass

def get_llm_provider(provider: str = None) -> LLMProvider:
    """Factory to get configured LLM provider."""
    pass

# providers/openai.py
class OpenAIProvider(LLMProvider):
    """OpenAI API implementation."""
    pass

# providers/ollama.py
class OllamaProvider(LLMProvider):
    """Ollama local model implementation."""
    pass
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the LLM abstraction layer for hybrid cloud/local support.

1. Read existing config for patterns:
   - backend/config.py (settings patterns)

2. Create directory structure:
   - backend/agents/__init__.py
   - backend/agents/providers/__init__.py

3. Create backend/agents/llm_provider.py with:
   - Abstract LLMProvider base class
   - generate() - single completion
   - generate_stream() - streaming completion
   - embed() - embeddings
   - Factory function get_llm_provider()

4. Create backend/agents/providers/openai.py with:
   - OpenAIProvider class
   - Uses openai async client
   - Reads API key from config

5. Create backend/agents/providers/ollama.py with:
   - OllamaProvider class
   - HTTP calls to local Ollama server
   - Configurable model and host

6. Update backend/config.py to add:
   - llm_provider: str (openai, ollama)
   - ollama_host: str
   - ollama_model: str

7. Commit: "Add LLM abstraction layer with OpenAI and Ollama support"
```

---

### Agent 7: Frontend Shell

**Scope:** Create chat and dashboard page layouts with mock data

**Files:**
- `frontend/src/pages/chat.tsx` (NEW)
- `frontend/src/pages/dashboard.tsx` (MODIFY - add memory stats)
- `frontend/src/components/chat/ChatMessage.tsx` (NEW)
- `frontend/src/components/chat/EvidenceCard.tsx` (NEW)

**Deliverables:**
```tsx
// chat.tsx - Main chat interface
export default function ChatPage() {
  // Message list with evidence citations
  // Input field with send button
  // Streaming response display
  // Evidence cards (expandable sources)
}

// ChatMessage.tsx - Individual message component
export function ChatMessage({ role, content, sources }) {
  // User/Assistant message styling
  // Source citations inline
  // Expandable evidence cards
}

// EvidenceCard.tsx - Source evidence display
export function EvidenceCard({ source }) {
  // Source type icon
  // Title and snippet
  // Confidence indicator
  // Link to original
}
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create the frontend chat and dashboard shell with mock data.

1. Read existing frontend patterns:
   - frontend/src/pages/onboarding.tsx (page patterns)
   - frontend/src/components/ (component patterns)

2. Create frontend/src/pages/chat.tsx with:
   - Full-height chat layout
   - Message list component
   - Input field with send button
   - Mock conversation data
   - Evidence cards for sources
   - Streaming response placeholder

3. Create frontend/src/components/chat/:
   - ChatMessage.tsx - message display
   - EvidenceCard.tsx - source citation card
   - ChatInput.tsx - input with send

4. Update frontend/src/pages/dashboard.tsx to add:
   - Memory stats cards (People, Events, Knowledge)
   - Quick query input
   - Recent prompts section (mock)

5. Add routes in App.tsx for /chat

6. Commit: "Add chat and dashboard UI shell"
```

---

## Execution Status Template

Create `.claude/epics/cognitive-memory/execution-status.md`:

```markdown
---
started: {datetime}
worktree: ../epic-cognitive-memory
branch: epic/cognitive-memory
---

# Execution Status: Cognitive Memory Schema

## Active Agents

| Agent | Task | Files | Status |
|-------|------|-------|--------|
| Agent-1 | Preference Models | preference.py | 🔄 In Progress |
| Agent-2 | Decision Models | decision.py | 🔄 In Progress |
| Agent-3 | Semantic Models | semantic.py | 🔄 In Progress |
| Agent-4 | Narrative Models | narrative.py | 🔄 In Progress |
| Agent-5 | Reasoning Models | reasoning.py | 🔄 In Progress |
| Agent-6 | LLM Abstraction | agents/*.py | 🔄 In Progress |
| Agent-7 | Frontend Shell | chat.tsx, dashboard.tsx | 🔄 In Progress |

## Completed

- None yet

## Next Phase (After Schema)

- Model enhancements (event.py, relationship.py, conversation.py)
- Database migration
- Google sync services
```

---

## Launch Commands

```bash
# Launch all 7 agents in parallel using Task tool
# Each agent works on independent files in the same worktree
```

**Single message with 7 Task tool calls:**

```yaml
# Agent 1
Task:
  description: "Preference memory models"
  subagent_type: "general-purpose"
  prompt: |
    {Agent 1 prompt from above}

# Agent 2
Task:
  description: "Decision memory models"
  subagent_type: "general-purpose"
  prompt: |
    {Agent 2 prompt from above}

# ... repeat for all 7 agents
```

---

## Coordination Rules

1. **File Isolation**: Each agent only modifies their assigned files
2. **Shared File**: `backend/db/models/__init__.py` - coordinate via sequential commits
3. **Commit Often**: Each agent commits after completing their work
4. **Push Regularly**: Push to remote for visibility
5. **No Conflicts**: File-level isolation means no merge conflicts

---

## Post-Completion

After all 7 agents complete:

1. **Verify all models created**:
   ```bash
   cd ../epic-cognitive-memory
   ls backend/db/models/
   ```

2. **Run model validation**:
   ```bash
   cd ../epic-cognitive-memory
   uv run python -c "from backend.db.models import *; print('All models imported successfully')"
   ```

3. **Create migration**:
   ```bash
   cd ../epic-cognitive-memory
   uv run alembic revision --autogenerate -m "Add cognitive memory schema"
   ```

4. **Run migration**:
   ```bash
   cd ../epic-cognitive-memory
   uv run alembic upgrade head
   ```

5. **Merge to main or continue to Phase 2**
