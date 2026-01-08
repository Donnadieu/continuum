# Session Handoff: Continuum Cognitive Memory Architecture

## Quick Start for New Session

```
Read these files in order, then execute:
1. .claude/plans/cognitive-memory-architecture.md (full roadmap)
2. Execute the phase you're on:
   - Week 1-2:  .claude/plans/weekly/week1-parallel-agents.md (7 agents)
   - Week 3-4:  .claude/plans/weekly/week3-4-google-sync.md (4 agents)
   - Week 5-6:  .claude/plans/weekly/week5-6-extractors.md (4 agents)
   - Week 7-8:  .claude/plans/weekly/week7-8-query-api.md (4 agents)
   - Week 9-10: .claude/plans/weekly/week9-10-progressive-capture.md (3 agents)
```

## All Phase Plans

| Phase | File | Agents | Focus |
|-------|------|--------|-------|
| Week 1-2 | `week1-parallel-agents.md` | 7 | Schema + LLM + Frontend shell |
| Week 3-4 | `week3-4-google-sync.md` | 4 | Gmail, Calendar, Contacts sync |
| Week 5-6 | `week5-6-extractors.md` | 4 | Person, Relationship, Event, Fact extraction |
| Week 7-8 | `week7-8-query-api.md` | 4 | Retriever, Chat API, Prompts API, Export |
| Week 9-10 | `week9-10-progressive-capture.md` | 3 | Prompt queue, Confidence, UI integration |

---

## Vision Alignment (Decided)

**What we're building:** Personal memory infrastructure — a structured, evidence-backed representation of human identity. The AI assistant is the interface, not the product.

**Key Decisions Made:**

| Decision | Answer |
|----------|--------|
| MVP Scope | Full cognitive architecture - schema is the product |
| Privacy Model | Hybrid - cloud default (OpenAI), local model option (Ollama) |
| Data Approach | Hybrid - extract what's clear, prompt for what's ambiguous |
| Portability | JSON export + API-ready schema |
| 90-Day Goal | Beta users actively testing |

**Core Principles:**
- Evidence-first invariant: Every claim traces to source or labeled as inference
- The assistant is the trojan horse for memory infrastructure
- Schema is the product - get it right

---

## Current State

- Onboarding flow complete (Google OAuth working)
- ~36% schema coverage of Technical Spec
- Need to build remaining 7 memory layers

---

## Immediate Action: Launch 7 Parallel Agents

### Pre-Launch Setup

```bash
# 1. Handle any uncommitted changes
git add .claude/plans/
git commit -m "Add cognitive memory architecture plans"

# 2. Create worktree
git checkout main
git pull origin main
git worktree add ../epic-cognitive-memory -b epic/cognitive-memory
cd ../epic-cognitive-memory
git push -u origin epic/cognitive-memory
```

### Agent Prompts (Launch All 7 in Parallel)

**IMPORTANT:** Launch all 7 agents in a single message using the Task tool with `run_in_background: true`

---

#### Agent 1: Preference Memory Models

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Preference memory layer models.

1. Read existing patterns:
   - backend/db/models/entity.py
   - backend/db/models/raw_artifact.py

2. Create backend/db/models/preference.py with:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text, ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from backend.db.models.base import Base

class Preference(Base):
    __tablename__ = "preferences"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    preference_type = Column(String(50), nullable=False)  # like, dislike, value, habit, aversion
    category = Column(String(100), nullable=False)  # food, communication, work, leisure
    subject = Column(String(255), nullable=False)
    description = Column(Text)
    strength = Column(String(20), default="moderate")  # strong, moderate, mild
    confidence = Column(Float, default=0.5)
    source_type = Column(String(20), default="inferred")  # stated, inferred, observed
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_accessed_at = Column(DateTime)
    access_count = Column(Integer, default=0)

    user = relationship("User", back_populates="preferences")

class CoreValue(Base):
    __tablename__ = "core_values"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    value_name = Column(String(100), nullable=False)  # honesty, family, achievement
    description = Column(Text)
    priority_rank = Column(Integer)
    confidence = Column(Float, default=0.5)
    source_type = Column(String(20), default="inferred")
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="core_values")

3. Update backend/db/models/__init__.py to export models
4. Commit: "Add Preference memory layer models"
```

---

#### Agent 2: Decision Memory Models

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Decision memory layer models.

1. Read existing patterns in backend/db/models/

2. Create backend/db/models/decision.py with:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from backend.db.models.base import Base

class Decision(Base):
    __tablename__ = "decisions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    decision_date = Column(DateTime)
    domain = Column(String(50))  # career, financial, personal, health
    summary = Column(String(500), nullable=False)
    context = Column(Text)
    decision_made = Column(Text, nullable=False)
    alternatives_considered = Column(JSONB)
    reasoning = Column(Text)
    outcome = Column(Text)
    outcome_evaluation = Column(String(20))  # positive, negative, neutral, mixed
    lessons_learned = Column(Text)
    significance = Column(String(20), default="moderate")  # major, moderate, minor
    confidence = Column(Float, default=0.5)
    source_type = Column(String(20), default="inferred")
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="decisions")

class DecisionPattern(Base):
    __tablename__ = "decision_patterns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    domain = Column(String(50))
    pattern_name = Column(String(200), nullable=False)
    pattern_description = Column(Text)
    supporting_decision_ids = Column(ARRAY(UUID(as_uuid=True)))
    confidence = Column(Float, default=0.5)
    first_observed = Column(DateTime)
    last_observed = Column(DateTime)
    occurrence_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="decision_patterns")

3. Update backend/db/models/__init__.py
4. Commit: "Add Decision memory layer models"
```

---

#### Agent 3: Semantic Knowledge Models

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Semantic memory layer models.

1. Read existing patterns in backend/db/models/

2. Create backend/db/models/semantic.py with:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from backend.db.models.base import Base

class SemanticKnowledge(Base):
    __tablename__ = "semantic_knowledge"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    domain = Column(String(100), nullable=False)  # technology, finance, cooking
    topic = Column(String(200), nullable=False)
    fact = Column(Text, nullable=False)
    fact_type = Column(String(50))  # definition, relationship, procedure, rule
    confidence = Column(Float, default=0.5)
    source_type = Column(String(20), default="extracted")  # learned, inferred, stated, extracted
    is_verified = Column(Boolean, default=False)
    related_knowledge_ids = Column(ARRAY(UUID(as_uuid=True)))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_accessed_at = Column(DateTime)
    access_count = Column(Integer, default=0)

    user = relationship("User", back_populates="semantic_knowledge")

class KnowledgeDomain(Base):
    __tablename__ = "knowledge_domains"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    domain_name = Column(String(100), nullable=False)
    description = Column(Text)
    expertise_level = Column(String(20), default="novice")  # novice, familiar, proficient, expert
    knowledge_count = Column(Integer, default=0)
    first_learned = Column(DateTime)
    last_updated = Column(DateTime)
    confidence = Column(Float, default=0.5)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="knowledge_domains")

3. Update backend/db/models/__init__.py
4. Commit: "Add Semantic memory layer models"
```

---

#### Agent 4: Autobiographical Narrative Models

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Autobiographical Narrative models.

1. Read existing patterns in backend/db/models/

2. Create backend/db/models/narrative.py with:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from backend.db.models.base import Base

class AutobiographicalNarrative(Base):
    __tablename__ = "autobiographical_narratives"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    version = Column(Integer, default=1)
    identity_summary = Column(Text)  # "Who am I?" synthesis
    life_chapters = Column(JSONB)
    key_relationships = Column(JSONB)
    core_values = Column(JSONB)
    defining_experiences = Column(JSONB)
    current_focus = Column(Text)
    aspirations = Column(Text)
    challenges = Column(Text)
    is_current = Column(Boolean, default=True)
    generated_at = Column(DateTime, default=datetime.utcnow)
    source_data_cutoff = Column(DateTime)
    confidence = Column(Float, default=0.5)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="narratives")
    chapters = relationship("NarrativeChapter", back_populates="narrative")

class NarrativeChapter(Base):
    __tablename__ = "narrative_chapters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    narrative_id = Column(UUID(as_uuid=True), ForeignKey("autobiographical_narratives.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    chapter_name = Column(String(200), nullable=False)
    time_period = Column(String(50))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    summary = Column(Text)
    key_events = Column(ARRAY(UUID(as_uuid=True)))
    key_people = Column(ARRAY(UUID(as_uuid=True)))
    themes = Column(ARRAY(Text))
    lessons = Column(Text)
    order_index = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    narrative = relationship("AutobiographicalNarrative", back_populates="chapters")
    user = relationship("User")

3. Update backend/db/models/__init__.py
4. Commit: "Add Autobiographical Narrative models"
```

---

#### Agent 5: Reasoning Pattern Models

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Reasoning Pattern models.

1. Read existing patterns in backend/db/models/

2. Create backend/db/models/reasoning.py with:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from backend.db.models.base import Base

class ReasoningPattern(Base):
    __tablename__ = "reasoning_patterns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    pattern_type = Column(String(50), nullable=False)  # argumentation, problem_solving, risk_assessment
    pattern_name = Column(String(200), nullable=False)
    description = Column(Text)
    examples = Column(ARRAY(Text))
    counter_examples = Column(ARRAY(Text))
    confidence = Column(Float, default=0.5)
    source_type = Column(String(20), default="inferred")
    is_verified = Column(Boolean, default=False)
    first_observed = Column(DateTime)
    last_observed = Column(DateTime)
    occurrence_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="reasoning_patterns")

class CommunicationProfile(Base):
    __tablename__ = "communication_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True)
    formality_level = Column(String(20), default="adaptive")  # formal, casual, adaptive
    directness = Column(String(20), default="balanced")  # direct, diplomatic, balanced
    detail_preference = Column(String(30), default="context_dependent")  # high_detail, summary
    tone = Column(ARRAY(Text))  # warm, professional, analytical
    vocabulary_level = Column(String(20), default="moderate")  # simple, moderate, advanced, technical
    preferred_channels = Column(ARRAY(Text))  # email, chat, call
    response_speed = Column(String(20), default="varies")  # quick, thoughtful, varies
    confidence = Column(Float, default=0.5)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="communication_profile")

3. Update backend/db/models/__init__.py
4. Commit: "Add Reasoning Pattern models"
```

---

#### Agent 6: LLM Abstraction Layer

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create LLM abstraction layer for hybrid cloud/local support.

1. Create directory structure:
   mkdir -p backend/agents/providers

2. Create backend/agents/__init__.py (empty or with exports)

3. Create backend/agents/llm_provider.py:

from abc import ABC, abstractmethod
from typing import List, Optional, AsyncIterator
from backend.config import settings

class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        """Generate a completion."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> AsyncIterator[str]:
        """Stream a completion."""
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Generate embeddings for text."""
        pass

def get_llm_provider(provider: Optional[str] = None) -> LLMProvider:
    """Factory function to get configured LLM provider."""
    provider = provider or getattr(settings, 'llm_provider', 'openai')

    if provider == "openai":
        from backend.agents.providers.openai import OpenAIProvider
        return OpenAIProvider()
    elif provider == "ollama":
        from backend.agents.providers.ollama import OllamaProvider
        return OllamaProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")

4. Create backend/agents/providers/__init__.py

5. Create backend/agents/providers/openai.py with OpenAI async implementation

6. Create backend/agents/providers/ollama.py with Ollama HTTP implementation

7. Update backend/config.py to add:
   llm_provider: str = Field(default="openai")
   ollama_host: str = Field(default="http://localhost:11434")
   ollama_model: str = Field(default="llama2")

8. Commit: "Add LLM abstraction layer with OpenAI and Ollama support"
```

---

#### Agent 7: Frontend Shell

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create frontend chat and dashboard shell with mock data.

1. Read existing patterns:
   - frontend/src/pages/onboarding.tsx
   - frontend/src/components/

2. Create frontend/src/pages/chat.tsx:
   - Full-height chat layout
   - Message list with user/assistant styling
   - Input field with send button
   - Mock conversation data for now
   - Evidence card components for sources

3. Create frontend/src/components/chat/:
   - ChatMessage.tsx - individual message display
   - ChatInput.tsx - input with send button
   - EvidenceCard.tsx - source citation card

4. Update frontend/src/pages/dashboard.tsx:
   - Add memory stats cards (People count, Events count, etc.)
   - Add quick query input
   - Add recent prompts section with mock data

5. Update frontend/src/App.tsx to add /chat route

6. Use existing shadcn/ui components and Tailwind styling

7. Commit: "Add chat and dashboard UI shell"
```

---

## Post-Execution Verification

After all agents complete:

```bash
cd ../epic-cognitive-memory

# Check all model files exist
ls backend/db/models/*.py

# Verify imports work
uv run python -c "from backend.db.models import *; print('Models OK')"

# Check LLM provider
uv run python -c "from backend.agents.llm_provider import get_llm_provider; print('LLM OK')"

# Check frontend builds
cd frontend && npm run build

# Create migration
cd .. && uv run alembic revision --autogenerate -m "Add cognitive memory schema"

# Run migration
uv run alembic upgrade head
```

---

## Reference Documents

- `.claude/prds/Continuum PRD v2.md` - Product requirements
- `/Users/donnadieu/Downloads/Continuum Technical Spec.docx` - Technical specification with 7 memory layers
- `.claude/plans/cognitive-memory-architecture.md` - Full implementation roadmap
- `.claude/plans/weekly/week1-parallel-agents.md` - Detailed agent specifications
