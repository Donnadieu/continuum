# Week 9-10: Progressive Capture

## Prerequisites
- Week 1-8 complete (full pipeline working)
- Query interface returning results

## Launch 3 Parallel Agents

---

### Agent 1: Prompt Queue System

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Implement the full prompt queue system for progressive capture.

1. Read existing code:
   - backend/api/v1/prompts.py (API already exists)
   - backend/db/models/ (all entity models)

2. Create backend/db/models/prompt.py:

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, ForeignKey, Text, Enum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
import enum

from backend.db.models.base import Base

class PromptStatus(str, enum.Enum):
    PENDING = "pending"
    ANSWERED = "answered"
    SKIPPED = "skipped"
    DISMISSED = "dismissed"
    EXPIRED = "expired"

class PromptType(str, enum.Enum):
    RELATIONSHIP = "relationship"
    PREFERENCE = "preference"
    SIGNIFICANCE = "significance"
    DISAMBIGUATION = "disambiguation"
    CONFIRMATION = "confirmation"

class UserPrompt(Base):
    __tablename__ = "user_prompts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    prompt_type = Column(String(50), nullable=False)
    question = Column(Text, nullable=False)
    context = Column(Text)

    # Related entity (optional)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("entities.id"))
    entity_type = Column(String(50))
    entity_name = Column(String(255))

    # Options for multiple choice
    options = Column(JSONB)  # [{"value": "colleague", "label": "Colleague"}]
    allow_custom = Column(Boolean, default=True)

    # Response
    status = Column(String(20), default="pending")
    answer = Column(String(255))
    custom_input = Column(Text)
    answered_at = Column(DateTime)

    # Priority and scheduling
    priority = Column(Integer, default=0)  # Higher = more important
    show_after = Column(DateTime)  # Don't show before this time
    expires_at = Column(DateTime)  # Auto-dismiss after this time

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User")
    entity = relationship("Entity")

3. Update backend/services/prompt_queue.py:

from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4
from datetime import datetime, timedelta
from sqlalchemy import select, and_, or_

from backend.db.session import get_session
from backend.db.models import Entity, Relationship, Preference, UserPrompt
from backend.db.models.prompt import PromptType, PromptStatus

class PromptQueue:
    """Manages progressive capture prompts."""

    async def get_pending(self, user_id: UUID, limit: int = 10) -> List[Dict[str, Any]]:
        """Get pending prompts for user."""
        async with get_session() as session:
            now = datetime.utcnow()

            result = await session.execute(
                select(UserPrompt)
                .where(
                    and_(
                        UserPrompt.user_id == user_id,
                        UserPrompt.status == PromptStatus.PENDING.value,
                        or_(
                            UserPrompt.show_after.is_(None),
                            UserPrompt.show_after <= now
                        ),
                        or_(
                            UserPrompt.expires_at.is_(None),
                            UserPrompt.expires_at > now
                        )
                    )
                )
                .order_by(UserPrompt.priority.desc(), UserPrompt.created_at)
                .limit(limit)
            )
            prompts = result.scalars().all()

            return [
                {
                    'id': p.id,
                    'type': p.prompt_type,
                    'question': p.question,
                    'context': p.context,
                    'entity_id': p.entity_id,
                    'entity_name': p.entity_name,
                    'options': p.options,
                    'allow_custom': p.allow_custom,
                    'priority': p.priority,
                    'created_at': p.created_at
                }
                for p in prompts
            ]

    async def process_response(
        self,
        user_id: UUID,
        prompt_id: UUID,
        answer: str,
        custom_input: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process user's response and update entities."""
        async with get_session() as session:
            prompt = await session.get(UserPrompt, prompt_id)

            if not prompt or prompt.user_id != user_id:
                raise ValueError("Prompt not found")

            if prompt.status != PromptStatus.PENDING.value:
                raise ValueError("Prompt already answered")

            # Update prompt
            prompt.status = PromptStatus.ANSWERED.value
            prompt.answer = answer
            prompt.custom_input = custom_input
            prompt.answered_at = datetime.utcnow()

            # Apply the answer to related entity
            updated = await self._apply_answer(session, prompt, answer, custom_input)

            await session.commit()
            return updated

    async def _apply_answer(
        self,
        session,
        prompt: UserPrompt,
        answer: str,
        custom_input: Optional[str]
    ) -> Dict[str, Any]:
        """Apply the user's answer to update entities."""
        result = {'type': prompt.prompt_type, 'applied': False}

        if prompt.prompt_type == PromptType.RELATIONSHIP.value:
            # Update relationship type
            if prompt.entity_id:
                rel = await session.get(Relationship, prompt.entity_id)
                if rel:
                    rel.relationship_type = custom_input or answer
                    rel.confidence = 1.0  # User confirmed
                    rel.is_verified = True
                    result['applied'] = True
                    result['updated_id'] = str(rel.id)

        elif prompt.prompt_type == PromptType.PREFERENCE.value:
            # Create or update preference
            pref = Preference(
                user_id=prompt.user_id,
                preference_type='stated',
                category=prompt.context or 'general',
                subject=prompt.entity_name or answer,
                description=custom_input,
                strength='strong',
                confidence=1.0,
                source_type='stated',
                is_verified=True
            )
            session.add(pref)
            result['applied'] = True
            result['created'] = 'preference'

        elif prompt.prompt_type == PromptType.SIGNIFICANCE.value:
            # Update event significance
            if prompt.entity_id:
                from backend.db.models import Event
                event = await session.get(Event, prompt.entity_id)
                if event:
                    significance_map = {'major': 0.9, 'moderate': 0.5, 'minor': 0.2}
                    event.significance_score = significance_map.get(answer, 0.5)
                    event.is_verified = True
                    result['applied'] = True

        elif prompt.prompt_type == PromptType.CONFIRMATION.value:
            # Mark entity as verified
            if prompt.entity_id:
                entity = await session.get(Entity, prompt.entity_id)
                if entity:
                    if answer == 'yes':
                        entity.confidence = 1.0
                        entity.is_verified = True
                    else:
                        entity.confidence = 0.0  # Mark as incorrect
                    result['applied'] = True

        return result

    async def skip_prompt(self, user_id: UUID, prompt_id: UUID):
        """Skip a prompt - will show again later."""
        async with get_session() as session:
            prompt = await session.get(UserPrompt, prompt_id)
            if prompt and prompt.user_id == user_id:
                prompt.status = PromptStatus.SKIPPED.value
                prompt.show_after = datetime.utcnow() + timedelta(days=1)
                await session.commit()

    async def dismiss_prompt(self, user_id: UUID, prompt_id: UUID):
        """Permanently dismiss a prompt."""
        async with get_session() as session:
            prompt = await session.get(UserPrompt, prompt_id)
            if prompt and prompt.user_id == user_id:
                prompt.status = PromptStatus.DISMISSED.value
                await session.commit()

    async def generate_prompts(self, user_id: UUID) -> int:
        """Generate new prompts based on low-confidence entities."""
        async with get_session() as session:
            generated = 0

            # Find low-confidence relationships
            from sqlalchemy import select
            result = await session.execute(
                select(Relationship)
                .where(
                    and_(
                        Relationship.user_id == user_id,
                        Relationship.confidence < 0.7,
                        Relationship.is_verified == False
                    )
                )
                .limit(5)
            )
            relationships = result.scalars().all()

            for rel in relationships:
                # Check if prompt already exists
                existing = await session.execute(
                    select(UserPrompt).where(
                        and_(
                            UserPrompt.entity_id == rel.id,
                            UserPrompt.status == PromptStatus.PENDING.value
                        )
                    )
                )
                if existing.scalar_one_or_none():
                    continue

                # Get entity names
                source = await session.get(Entity, rel.source_entity_id)
                target = await session.get(Entity, rel.target_entity_id)

                if source and target:
                    prompt = UserPrompt(
                        user_id=user_id,
                        prompt_type=PromptType.RELATIONSHIP.value,
                        question=f"How would you describe your relationship with {target.name}?",
                        context=f"You've interacted with {target.name} multiple times",
                        entity_id=rel.id,
                        entity_type='relationship',
                        entity_name=target.name,
                        options=[
                            {"value": "colleague", "label": "Colleague"},
                            {"value": "friend", "label": "Friend"},
                            {"value": "family", "label": "Family"},
                            {"value": "client", "label": "Client"},
                            {"value": "manager", "label": "Manager"},
                            {"value": "report", "label": "Direct Report"}
                        ],
                        priority=5
                    )
                    session.add(prompt)
                    generated += 1

            await session.commit()
            return generated

4. Add migration for user_prompts table

5. Commit: "Implement full prompt queue system"
```

---

### Agent 2: Confidence Scoring Service

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create confidence scoring and decay service.

1. Create backend/services/confidence.py:

from typing import List, Optional, Dict
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy import select, update, and_
import math

from backend.db.session import get_session
from backend.db.models import Entity, Relationship, Preference, SemanticKnowledge, Event

class ConfidenceService:
    """Manages confidence scoring and temporal decay."""

    # Decay parameters
    HALF_LIFE_DAYS = 180  # Confidence halves every 6 months without reinforcement
    MIN_CONFIDENCE = 0.1  # Never decay below this
    REINFORCEMENT_BOOST = 0.1  # Boost when accessed

    async def apply_decay(self, user_id: UUID) -> Dict[str, int]:
        """Apply time-based confidence decay to all entities."""
        now = datetime.utcnow()
        results = {'entities': 0, 'relationships': 0, 'knowledge': 0}

        async with get_session() as session:
            # Decay entities
            result = await session.execute(
                select(Entity).where(
                    and_(
                        Entity.user_id == user_id,
                        Entity.is_verified == False,  # Don't decay verified
                        Entity.last_accessed_at.isnot(None)
                    )
                )
            )
            entities = result.scalars().all()

            for entity in entities:
                new_confidence = self._calculate_decay(
                    entity.confidence,
                    entity.last_accessed_at,
                    now
                )
                if new_confidence != entity.confidence:
                    entity.confidence = new_confidence
                    results['entities'] += 1

            # Decay relationships
            result = await session.execute(
                select(Relationship).where(
                    and_(
                        Relationship.user_id == user_id,
                        Relationship.is_verified == False
                    )
                )
            )
            relationships = result.scalars().all()

            for rel in relationships:
                last_access = rel.updated_at or rel.created_at
                new_confidence = self._calculate_decay(
                    rel.confidence,
                    last_access,
                    now
                )
                if new_confidence != rel.confidence:
                    rel.confidence = new_confidence
                    results['relationships'] += 1

            # Decay semantic knowledge
            result = await session.execute(
                select(SemanticKnowledge).where(
                    and_(
                        SemanticKnowledge.user_id == user_id,
                        SemanticKnowledge.is_verified == False
                    )
                )
            )
            knowledge = result.scalars().all()

            for k in knowledge:
                last_access = k.last_accessed_at or k.created_at
                new_confidence = self._calculate_decay(
                    k.confidence,
                    last_access,
                    now
                )
                if new_confidence != k.confidence:
                    k.confidence = new_confidence
                    results['knowledge'] += 1

            await session.commit()

        return results

    def _calculate_decay(
        self,
        current_confidence: float,
        last_access: datetime,
        now: datetime
    ) -> float:
        """Calculate decayed confidence using exponential decay."""
        days_elapsed = (now - last_access).days

        if days_elapsed <= 0:
            return current_confidence

        # Exponential decay: C(t) = C0 * (0.5)^(t/half_life)
        decay_factor = math.pow(0.5, days_elapsed / self.HALF_LIFE_DAYS)
        new_confidence = current_confidence * decay_factor

        return max(new_confidence, self.MIN_CONFIDENCE)

    async def reinforce(self, entity_type: str, entity_id: UUID) -> float:
        """Reinforce confidence when entity is accessed."""
        async with get_session() as session:
            model_map = {
                'entity': Entity,
                'relationship': Relationship,
                'knowledge': SemanticKnowledge,
                'event': Event
            }

            model = model_map.get(entity_type)
            if not model:
                return 0.0

            entity = await session.get(model, entity_id)
            if not entity:
                return 0.0

            # Boost confidence
            old_confidence = entity.confidence
            entity.confidence = min(1.0, entity.confidence + self.REINFORCEMENT_BOOST)

            # Update access tracking
            if hasattr(entity, 'last_accessed_at'):
                entity.last_accessed_at = datetime.utcnow()
            if hasattr(entity, 'access_count'):
                entity.access_count = (entity.access_count or 0) + 1

            await session.commit()

            return entity.confidence

    async def get_low_confidence_items(
        self,
        user_id: UUID,
        threshold: float = 0.5,
        limit: int = 20
    ) -> Dict[str, List[Dict]]:
        """Get items with low confidence for review."""
        items = {'entities': [], 'relationships': [], 'knowledge': []}

        async with get_session() as session:
            # Low confidence entities
            result = await session.execute(
                select(Entity).where(
                    and_(
                        Entity.user_id == user_id,
                        Entity.confidence < threshold,
                        Entity.is_verified == False
                    )
                ).order_by(Entity.confidence).limit(limit)
            )
            items['entities'] = [
                {'id': str(e.id), 'name': e.name, 'confidence': e.confidence}
                for e in result.scalars().all()
            ]

            # Low confidence relationships
            result = await session.execute(
                select(Relationship).where(
                    and_(
                        Relationship.user_id == user_id,
                        Relationship.confidence < threshold,
                        Relationship.is_verified == False
                    )
                ).order_by(Relationship.confidence).limit(limit)
            )
            items['relationships'] = [
                {'id': str(r.id), 'type': r.relationship_type, 'confidence': r.confidence}
                for r in result.scalars().all()
            ]

            # Low confidence knowledge
            result = await session.execute(
                select(SemanticKnowledge).where(
                    and_(
                        SemanticKnowledge.user_id == user_id,
                        SemanticKnowledge.confidence < threshold,
                        SemanticKnowledge.is_verified == False
                    )
                ).order_by(SemanticKnowledge.confidence).limit(limit)
            )
            items['knowledge'] = [
                {'id': str(k.id), 'fact': k.fact[:100], 'confidence': k.confidence}
                for k in result.scalars().all()
            ]

        return items

    async def calculate_overall_confidence(self, user_id: UUID) -> Dict[str, float]:
        """Calculate overall confidence metrics for user's knowledge base."""
        async with get_session() as session:
            from sqlalchemy import func

            metrics = {}

            # Average confidence by type
            for name, model in [
                ('entities', Entity),
                ('relationships', Relationship),
                ('knowledge', SemanticKnowledge)
            ]:
                result = await session.execute(
                    select(func.avg(model.confidence)).where(
                        model.user_id == user_id
                    )
                )
                avg = result.scalar()
                metrics[f'{name}_avg_confidence'] = float(avg) if avg else 0.0

                # Count verified
                result = await session.execute(
                    select(func.count()).where(
                        and_(
                            model.user_id == user_id,
                            model.is_verified == True
                        )
                    )
                )
                metrics[f'{name}_verified_count'] = result.scalar() or 0

            return metrics

2. Create scheduled task for decay:

# backend/services/scheduled_tasks.py

import asyncio
from backend.services.confidence import ConfidenceService
from backend.services.prompt_queue import PromptQueue

async def run_daily_maintenance():
    """Run daily maintenance tasks."""
    confidence_service = ConfidenceService()
    prompt_queue = PromptQueue()

    # Get all user IDs
    async with get_session() as session:
        result = await session.execute("SELECT id FROM users")
        user_ids = [row[0] for row in result]

    for user_id in user_ids:
        # Apply confidence decay
        await confidence_service.apply_decay(user_id)

        # Generate new prompts
        await prompt_queue.generate_prompts(user_id)

3. Commit: "Add confidence scoring and decay service"
```

---

### Agent 3: Prompt UI Integration

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Integrate prompts into dashboard UI.

1. Read existing frontend:
   - frontend/src/pages/dashboard.tsx
   - frontend/src/lib/api.ts

2. Create frontend/src/components/prompts/PromptCard.tsx:

import { useState } from 'react'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Check, X, SkipForward } from 'lucide-react'

interface PromptOption {
  value: string
  label: string
  description?: string
}

interface Prompt {
  id: string
  type: string
  question: string
  context?: string
  entityName?: string
  options?: PromptOption[]
  allowCustom: boolean
}

interface PromptCardProps {
  prompt: Prompt
  onRespond: (promptId: string, answer: string, customInput?: string) => void
  onSkip: (promptId: string) => void
  onDismiss: (promptId: string) => void
}

export function PromptCard({ prompt, onRespond, onSkip, onDismiss }: PromptCardProps) {
  const [selectedOption, setSelectedOption] = useState<string | null>(null)
  const [customInput, setCustomInput] = useState('')
  const [isCustom, setIsCustom] = useState(false)

  const handleSubmit = () => {
    if (isCustom && customInput) {
      onRespond(prompt.id, 'custom', customInput)
    } else if (selectedOption) {
      onRespond(prompt.id, selectedOption)
    }
  }

  return (
    <Card className="mb-4">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">{prompt.question}</CardTitle>
          <Badge variant="secondary">{prompt.type}</Badge>
        </div>
        {prompt.context && (
          <p className="text-sm text-muted-foreground">{prompt.context}</p>
        )}
      </CardHeader>

      <CardContent className="pb-2">
        {prompt.options && (
          <div className="grid grid-cols-2 gap-2 mb-3">
            {prompt.options.map((option) => (
              <Button
                key={option.value}
                variant={selectedOption === option.value ? 'default' : 'outline'}
                className="justify-start"
                onClick={() => {
                  setSelectedOption(option.value)
                  setIsCustom(false)
                }}
              >
                {option.label}
              </Button>
            ))}
          </div>
        )}

        {prompt.allowCustom && (
          <div className="mt-2">
            <Button
              variant={isCustom ? 'default' : 'ghost'}
              size="sm"
              onClick={() => {
                setIsCustom(true)
                setSelectedOption(null)
              }}
            >
              Other...
            </Button>
            {isCustom && (
              <Input
                className="mt-2"
                placeholder="Enter your answer..."
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
              />
            )}
          </div>
        )}
      </CardContent>

      <CardFooter className="flex justify-between pt-2">
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={() => onSkip(prompt.id)}>
            <SkipForward className="w-4 h-4 mr-1" />
            Skip
          </Button>
          <Button variant="ghost" size="sm" onClick={() => onDismiss(prompt.id)}>
            <X className="w-4 h-4 mr-1" />
            Dismiss
          </Button>
        </div>
        <Button
          onClick={handleSubmit}
          disabled={!selectedOption && (!isCustom || !customInput)}
        >
          <Check className="w-4 h-4 mr-1" />
          Confirm
        </Button>
      </CardFooter>
    </Card>
  )
}

3. Create frontend/src/components/prompts/PromptQueue.tsx:

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { PromptCard } from './PromptCard'
import { Loader2 } from 'lucide-react'
import { api } from '@/lib/api'

export function PromptQueue() {
  const queryClient = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['prompts'],
    queryFn: async () => {
      const response = await api.get('/api/v1/prompts')
      return response.data
    }
  })

  const respondMutation = useMutation({
    mutationFn: async ({ promptId, answer, customInput }: {
      promptId: string
      answer: string
      customInput?: string
    }) => {
      await api.post(`/api/v1/prompts/${promptId}/respond`, {
        prompt_id: promptId,
        answer,
        custom_input: customInput
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prompts'] })
    }
  })

  const skipMutation = useMutation({
    mutationFn: async (promptId: string) => {
      await api.post(`/api/v1/prompts/${promptId}/skip`)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prompts'] })
    }
  })

  const dismissMutation = useMutation({
    mutationFn: async (promptId: string) => {
      await api.post(`/api/v1/prompts/${promptId}/dismiss`)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prompts'] })
    }
  })

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>
    )
  }

  const prompts = data?.prompts || []

  if (prompts.length === 0) {
    return (
      <div className="text-center p-8 text-muted-foreground">
        <p>No prompts right now. Check back later!</p>
      </div>
    )
  }

  return (
    <div>
      <h3 className="text-lg font-semibold mb-4">Help me learn about you</h3>
      {prompts.map((prompt: any) => (
        <PromptCard
          key={prompt.id}
          prompt={{
            id: prompt.id,
            type: prompt.type,
            question: prompt.question,
            context: prompt.context,
            entityName: prompt.entity_name,
            options: prompt.options,
            allowCustom: prompt.allow_custom
          }}
          onRespond={(id, answer, custom) =>
            respondMutation.mutate({ promptId: id, answer, customInput: custom })
          }
          onSkip={(id) => skipMutation.mutate(id)}
          onDismiss={(id) => dismissMutation.mutate(id)}
        />
      ))}
    </div>
  )
}

4. Update frontend/src/pages/dashboard.tsx to include PromptQueue:

// Add to dashboard
import { PromptQueue } from '@/components/prompts/PromptQueue'

// In the dashboard layout, add a section:
<div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
  {/* Stats and main content */}
  <div className="lg:col-span-2">
    {/* ... existing content ... */}
  </div>

  {/* Prompts sidebar */}
  <div className="lg:col-span-1">
    <PromptQueue />
  </div>
</div>

5. Commit: "Add prompt UI components and dashboard integration"
```

---

## Post-Completion

```bash
# Test prompt system
uv run pytest tests/services/test_prompt_queue.py
uv run pytest tests/services/test_confidence.py

# Generate test prompts
uv run python -c "
from backend.services.prompt_queue import PromptQueue
import asyncio

async def test():
    queue = PromptQueue()
    count = await queue.generate_prompts(user_id)
    print(f'Generated {count} prompts')

asyncio.run(test())
"

# Test frontend
cd frontend && npm run build
```
