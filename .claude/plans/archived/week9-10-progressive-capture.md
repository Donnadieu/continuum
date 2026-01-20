# Week 9-10: Progressive Capture

## Prerequisites
- Week 1-8 complete (full pipeline working)
- Query interface returning results
- Neo4j indexed, canonical files in Storage

## Infrastructure

**Prompt Queue:** Supabase Postgres (session/metadata table)
**Corrections Applied To:** Supabase Storage (canonical JSON) + Neo4j (index)
**Confidence Analysis:** Neo4j queries for low-confidence entities

---

## Launch 3 Parallel Agents

---

### Agent 1: Prompt Queue System

**Scope:** Implement prompt queue with Supabase Postgres, apply corrections to canonical Storage + Neo4j

**Files:**
- `backend/services/prompt_queue.py` (NEW)
- `backend/api/v1/prompts.py` (NEW)

**Deliverables:**
```python
# backend/services/prompt_queue.py

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from supabase import create_client, Client
import json

from backend.config import settings
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import extract_id_from_urn

class PromptStatus:
    PENDING = "pending"
    ANSWERED = "answered"
    SKIPPED = "skipped"
    DISMISSED = "dismissed"
    EXPIRED = "expired"

class PromptType:
    RELATIONSHIP = "relationship"
    PREFERENCE = "preference"
    SIGNIFICANCE = "significance"
    DISAMBIGUATION = "disambiguation"
    CONFIRMATION = "confirmation"

class PromptQueue:
    """Manages progressive capture prompts using Supabase Postgres."""

    def __init__(
        self,
        storage: Optional[StorageService] = None,
        graph: Optional[Neo4jService] = None
    ):
        self.supabase: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_key
        )
        self.storage = storage or get_storage_service()
        self.graph = graph

    async def get_pending(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get pending prompts for user from Postgres."""
        now = datetime.utcnow().isoformat()

        response = self.supabase.table('user_prompts').select('*').eq(
            'user_id', user_id
        ).eq('status', PromptStatus.PENDING).or_(
            f'show_after.is.null,show_after.lte.{now}'
        ).or_(
            f'expires_at.is.null,expires_at.gt.{now}'
        ).order('priority', desc=True).order('created_at').limit(limit).execute()

        return [
            {
                'id': p['id'],
                'type': p['prompt_type'],
                'question': p['question'],
                'context': p['context'],
                'entity_id': p['entity_id'],
                'entity_type': p['entity_type'],
                'entity_name': p['entity_name'],
                'options': p['options'],
                'allow_custom': p['allow_custom'],
                'priority': p['priority'],
                'created_at': p['created_at']
            }
            for p in response.data
        ]

    async def create_prompt(
        self,
        user_id: str,
        prompt_type: str,
        question: str,
        context: Optional[str] = None,
        entity_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_name: Optional[str] = None,
        options: Optional[List[Dict]] = None,
        priority: int = 0
    ) -> Dict[str, Any]:
        """Create a new prompt in Postgres."""
        response = self.supabase.table('user_prompts').insert({
            'user_id': user_id,
            'prompt_type': prompt_type,
            'question': question,
            'context': context,
            'entity_id': entity_id,
            'entity_type': entity_type,
            'entity_name': entity_name,
            'options': options,
            'allow_custom': True,
            'status': PromptStatus.PENDING,
            'priority': priority,
            'created_at': datetime.utcnow().isoformat()
        }).execute()

        return response.data[0] if response.data else None

    async def process_response(
        self,
        user_id: str,
        prompt_id: str,
        answer: str,
        custom_input: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process user's response and update canonical storage + Neo4j."""
        # Get the prompt
        response = self.supabase.table('user_prompts').select('*').eq(
            'id', prompt_id
        ).eq('user_id', user_id).execute()

        if not response.data:
            raise ValueError("Prompt not found")

        prompt = response.data[0]

        if prompt['status'] != PromptStatus.PENDING:
            raise ValueError("Prompt already answered")

        # Update prompt status in Postgres
        self.supabase.table('user_prompts').update({
            'status': PromptStatus.ANSWERED,
            'answer': answer,
            'custom_input': custom_input,
            'answered_at': datetime.utcnow().isoformat()
        }).eq('id', prompt_id).execute()

        # Apply the answer to canonical storage + Neo4j
        result = await self._apply_answer(user_id, prompt, answer, custom_input)

        return result

    async def _apply_answer(
        self,
        user_id: str,
        prompt: Dict,
        answer: str,
        custom_input: Optional[str]
    ) -> Dict[str, Any]:
        """Apply the user's answer to canonical storage and Neo4j index."""
        result = {'type': prompt['prompt_type'], 'applied': False}

        if prompt['prompt_type'] == PromptType.RELATIONSHIP:
            # Update relationship in canonical storage
            if prompt['entity_id']:
                record_id = extract_id_from_urn(prompt['entity_id'])
                record = await self.storage.read_memory(user_id, 'relationship', record_id)
                
                if record:
                    record['relationship_type'] = custom_input or answer
                    record['confidence'] = 1.0
                    record['is_verified'] = True
                    record['updated_at'] = datetime.utcnow().isoformat()
                    record['version'] = record.get('version', 1) + 1

                    # Write back to storage
                    await self.storage.write_memory(user_id, 'relationship', record_id, record)

                    # Update Neo4j index
                    if self.graph:
                        person_id = record.get('person', {}).get('@ref')
                        if person_id:
                            await self.graph.query(
                                """
                                MATCH (u:User {id: $user_id})-[r:KNOWS]->(p:Person {id: $person_id})
                                SET r.relationship_type = $type,
                                    r.confidence = 1.0,
                                    r.is_verified = true
                                """,
                                {
                                    'user_id': user_id,
                                    'person_id': person_id,
                                    'type': custom_input or answer
                                }
                            )

                    result['applied'] = True
                    result['updated_id'] = prompt['entity_id']

        elif prompt['prompt_type'] == PromptType.PREFERENCE:
            # Create new preference in canonical storage
            from backend.memory.schemas.base import create_urn
            
            pref_id = create_urn('preference')
            now = datetime.utcnow().isoformat()
            
            pref_record = {
                '@context': 'https://continuum.dev/schema/v1',
                '@type': 'Preference',
                '@id': pref_id,
                'user_id': user_id,
                'created_at': now,
                'updated_at': now,
                'version': 1,
                'preference_type': 'like' if answer in ['yes', 'like'] else 'dislike',
                'category': prompt['context'] or 'general',
                'subject': prompt['entity_name'] or answer,
                'description': custom_input or '',
                'strength': 'strong',
                'confidence': 1.0,
                'source_type': 'stated',
                'is_verified': True,
                'claims': [],
                'evidence': []
            }

            await self.storage.write_memory(
                user_id, 'preference', pref_id.split(':')[-1], pref_record
            )

            # Index in Neo4j
            if self.graph:
                await self.graph.index_record_dict(user_id, 'Preference', pref_record)

            result['applied'] = True
            result['created_id'] = pref_id

        elif prompt['prompt_type'] == PromptType.SIGNIFICANCE:
            # Update episode significance
            if prompt['entity_id']:
                record_id = extract_id_from_urn(prompt['entity_id'])
                record = await self.storage.read_memory(user_id, 'episode', record_id)

                if record:
                    significance_map = {'major': 0.9, 'moderate': 0.5, 'minor': 0.2}
                    record['significance_score'] = significance_map.get(answer, 0.5)
                    record['is_verified'] = True
                    record['updated_at'] = datetime.utcnow().isoformat()
                    record['version'] = record.get('version', 1) + 1

                    await self.storage.write_memory(user_id, 'episode', record_id, record)

                    if self.graph:
                        await self.graph.query(
                            """
                            MATCH (e:Episode {id: $episode_id})
                            SET e.significance_score = $score, e.is_verified = true
                            """,
                            {'episode_id': prompt['entity_id'], 'score': significance_map.get(answer, 0.5)}
                        )

                    result['applied'] = True

        elif prompt['prompt_type'] == PromptType.CONFIRMATION:
            # Verify or reject an entity
            if prompt['entity_id'] and prompt['entity_type']:
                record_id = extract_id_from_urn(prompt['entity_id'])
                record = await self.storage.read_memory(user_id, prompt['entity_type'].lower(), record_id)

                if record:
                    if answer == 'yes':
                        record['confidence'] = 1.0
                        record['is_verified'] = True
                    else:
                        record['confidence'] = 0.0
                        record['is_verified'] = False
                    
                    record['updated_at'] = datetime.utcnow().isoformat()
                    record['version'] = record.get('version', 1) + 1

                    await self.storage.write_memory(
                        user_id, prompt['entity_type'].lower(), record_id, record
                    )

                    if self.graph:
                        await self.graph.query(
                            f"""
                            MATCH (n:{prompt['entity_type']} {{id: $entity_id}})
                            SET n.confidence = $conf, n.is_verified = $verified
                            """,
                            {
                                'entity_id': prompt['entity_id'],
                                'conf': 1.0 if answer == 'yes' else 0.0,
                                'verified': answer == 'yes'
                            }
                        )

                    result['applied'] = True

        elif prompt['prompt_type'] == PromptType.DISAMBIGUATION:
            # Handle disambiguation (e.g., two people with same name)
            if custom_input and prompt['entity_id']:
                record_id = extract_id_from_urn(prompt['entity_id'])
                record = await self.storage.read_memory(user_id, 'person', record_id)

                if record:
                    # Update canonical name with disambiguation
                    record['canonical_name'] = custom_input
                    record['updated_at'] = datetime.utcnow().isoformat()
                    record['version'] = record.get('version', 1) + 1

                    await self.storage.write_memory(user_id, 'person', record_id, record)

                    if self.graph:
                        await self.graph.query(
                            """
                            MATCH (p:Person {id: $person_id})
                            SET p.canonical_name = $name
                            """,
                            {'person_id': prompt['entity_id'], 'name': custom_input}
                        )

                    result['applied'] = True

        return result

    async def skip_prompt(self, user_id: str, prompt_id: str):
        """Skip a prompt - will show again later."""
        show_after = (datetime.utcnow() + timedelta(days=1)).isoformat()
        
        self.supabase.table('user_prompts').update({
            'status': PromptStatus.SKIPPED,
            'show_after': show_after
        }).eq('id', prompt_id).eq('user_id', user_id).execute()

    async def dismiss_prompt(self, user_id: str, prompt_id: str):
        """Permanently dismiss a prompt."""
        self.supabase.table('user_prompts').update({
            'status': PromptStatus.DISMISSED
        }).eq('id', prompt_id).eq('user_id', user_id).execute()

    async def get_stats(self, user_id: str) -> Dict[str, int]:
        """Get prompt statistics."""
        response = self.supabase.table('user_prompts').select(
            'status', count='exact'
        ).eq('user_id', user_id).execute()

        stats = {'pending': 0, 'answered': 0, 'skipped': 0, 'dismissed': 0}
        for row in response.data:
            status = row.get('status', 'pending')
            stats[status] = stats.get(status, 0) + 1

        return stats
```

**API Endpoints:**
```python
# backend/api/v1/prompts.py

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from backend.auth.dependencies import get_current_user
from backend.services.prompt_queue import PromptQueue
from backend.graph.service import Neo4jService
from backend.config import settings

router = APIRouter(prefix="/prompts", tags=["prompts"])

class PromptResponse(BaseModel):
    answer: str
    custom_input: Optional[str] = None

def get_prompt_queue():
    graph = Neo4jService(
        settings.neo4j_uri,
        settings.neo4j_username,
        settings.neo4j_password
    )
    return PromptQueue(graph=graph)

@router.get("")
async def get_prompts(
    current_user = Depends(get_current_user),
    limit: int = 10
):
    """Get pending prompts for user."""
    queue = get_prompt_queue()
    prompts = await queue.get_pending(str(current_user.id), limit)
    return {'prompts': prompts}

@router.post("/{prompt_id}/respond")
async def respond_to_prompt(
    prompt_id: str,
    response: PromptResponse,
    current_user = Depends(get_current_user)
):
    """Submit a response to a prompt."""
    queue = get_prompt_queue()
    
    try:
        result = await queue.process_response(
            str(current_user.id),
            prompt_id,
            response.answer,
            response.custom_input
        )
        return {'status': 'success', 'result': result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{prompt_id}/skip")
async def skip_prompt(
    prompt_id: str,
    current_user = Depends(get_current_user)
):
    """Skip a prompt - will show again later."""
    queue = get_prompt_queue()
    await queue.skip_prompt(str(current_user.id), prompt_id)
    return {'status': 'skipped'}

@router.post("/{prompt_id}/dismiss")
async def dismiss_prompt(
    prompt_id: str,
    current_user = Depends(get_current_user)
):
    """Permanently dismiss a prompt."""
    queue = get_prompt_queue()
    await queue.dismiss_prompt(str(current_user.id), prompt_id)
    return {'status': 'dismissed'}

@router.get("/stats")
async def get_prompt_stats(current_user = Depends(get_current_user)):
    """Get prompt statistics."""
    queue = get_prompt_queue()
    stats = await queue.get_stats(str(current_user.id))
    return stats

@router.post("/generate")
async def generate_prompts(current_user = Depends(get_current_user)):
    """Manually trigger prompt generation."""
    from backend.services.confidence import ConfidenceScorer
    
    scorer = ConfidenceScorer()
    count = await scorer.generate_prompts_for_low_confidence(str(current_user.id))
    return {'generated': count}
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Implement the full prompt queue system with Supabase Postgres and canonical storage updates.

1. Read existing code:
   - backend/storage/interface.py
   - backend/graph/service.py
   - backend/memory/schemas/base.py

2. Create backend/services/prompt_queue.py with:
   - PromptQueue class
   - get_pending() - get prompts from Postgres
   - create_prompt() - create new prompt
   - process_response() - update canonical storage AND Neo4j
   - _apply_answer() - apply corrections to both storage and graph
   - skip_prompt(), dismiss_prompt()
   - All corrections flow to both Storage and Neo4j

3. Create backend/api/v1/prompts.py with:
   - GET /prompts - list pending
   - POST /prompts/{id}/respond - submit answer
   - POST /prompts/{id}/skip - skip for later
   - POST /prompts/{id}/dismiss - permanent dismiss
   - GET /prompts/stats - statistics
   - POST /prompts/generate - trigger generation

4. Add tests in tests/services/test_prompt_queue.py

5. Commit: "Add prompt queue with canonical storage updates"
```

---

### Agent 2: Confidence Scoring System

**Scope:** Analyze entities for low confidence and generate prompts

**Files:**
- `backend/services/confidence.py` (NEW)

**Deliverables:**
```python
from typing import List, Dict, Any, Optional
from datetime import datetime

from backend.graph.service import Neo4jService
from backend.services.prompt_queue import PromptQueue, PromptType
from backend.config import settings

# Relationship options for prompts
RELATIONSHIP_OPTIONS = [
    {'value': 'colleague', 'label': 'Colleague'},
    {'value': 'friend', 'label': 'Friend'},
    {'value': 'family', 'label': 'Family'},
    {'value': 'manager', 'label': 'Manager'},
    {'value': 'report', 'label': 'Direct Report'},
    {'value': 'client', 'label': 'Client'},
    {'value': 'vendor', 'label': 'Vendor'},
    {'value': 'acquaintance', 'label': 'Acquaintance'},
]

SIGNIFICANCE_OPTIONS = [
    {'value': 'major', 'label': 'Major - Life changing or very important'},
    {'value': 'moderate', 'label': 'Moderate - Notable event'},
    {'value': 'minor', 'label': 'Minor - Routine or forgettable'},
]

class ConfidenceScorer:
    """Analyzes entities for confidence and generates prompts."""

    def __init__(self, graph: Optional[Neo4jService] = None):
        self.graph = graph or Neo4jService(
            settings.neo4j_uri,
            settings.neo4j_username,
            settings.neo4j_password
        )
        self.prompt_queue = PromptQueue(graph=self.graph)

    async def get_low_confidence_entities(
        self,
        user_id: str,
        threshold: float = 0.7,
        limit: int = 20
    ) -> Dict[str, List[Dict]]:
        """Get entities with confidence below threshold from Neo4j."""
        result = {
            'people': [],
            'relationships': [],
            'episodes': []
        }

        # Low confidence people
        people_result = await self.graph.query(
            """
            MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
            WHERE p.confidence < $threshold AND (p.is_verified IS NULL OR p.is_verified = false)
            RETURN p.id as id, p.canonical_name as name, p.confidence as confidence,
                   p.current_company as company, p.emails as emails
            ORDER BY p.confidence ASC
            LIMIT $limit
            """,
            {'user_id': user_id, 'threshold': threshold, 'limit': limit}
        )
        result['people'] = people_result

        # Relationships without type or low confidence
        rel_result = await self.graph.query(
            """
            MATCH (u:User {id: $user_id})-[r:KNOWS]->(p:Person)
            WHERE (r.relationship_type IS NULL OR r.confidence < $threshold)
                  AND (r.is_verified IS NULL OR r.is_verified = false)
            RETURN p.id as person_id, p.canonical_name as person_name,
                   r.relationship_type as current_type, r.confidence as confidence
            ORDER BY r.confidence ASC
            LIMIT $limit
            """,
            {'user_id': user_id, 'threshold': threshold, 'limit': limit}
        )
        result['relationships'] = rel_result

        # Episodes without significance rating
        episode_result = await self.graph.query(
            """
            MATCH (u:User {id: $user_id})-[:OWNS]->(e:Episode)
            WHERE e.significance_score = 0.5 AND (e.is_verified IS NULL OR e.is_verified = false)
            RETURN e.id as id, e.summary as summary, e.occurred_at as date,
                   e.episode_type as type
            ORDER BY e.occurred_at DESC
            LIMIT $limit
            """,
            {'user_id': user_id, 'limit': limit}
        )
        result['episodes'] = episode_result

        return result

    async def generate_prompts_for_low_confidence(
        self,
        user_id: str,
        max_prompts: int = 10
    ) -> int:
        """Generate prompts for low-confidence entities."""
        generated = 0
        low_conf = await self.get_low_confidence_entities(user_id)

        # Check for existing pending prompts to avoid duplicates
        existing = await self.prompt_queue.get_pending(user_id, limit=100)
        existing_entity_ids = {p.get('entity_id') for p in existing if p.get('entity_id')}

        # Generate relationship prompts
        for rel in low_conf['relationships'][:max_prompts]:
            if rel.get('person_id') in existing_entity_ids:
                continue

            person_name = rel.get('person_name', 'this person')
            current_type = rel.get('current_type')

            if current_type:
                question = f"Is '{current_type}' the right way to describe your relationship with {person_name}?"
            else:
                question = f"How would you describe your relationship with {person_name}?"

            await self.prompt_queue.create_prompt(
                user_id=user_id,
                prompt_type=PromptType.RELATIONSHIP,
                question=question,
                entity_id=rel.get('person_id'),
                entity_type='Relationship',
                entity_name=person_name,
                options=RELATIONSHIP_OPTIONS,
                priority=2  # Higher priority for relationships
            )
            generated += 1

            if generated >= max_prompts:
                return generated

        # Generate person confirmation prompts
        for person in low_conf['people'][:max_prompts - generated]:
            if person.get('id') in existing_entity_ids:
                continue

            name = person.get('name', 'Unknown')
            company = person.get('company')
            
            context = f"Company: {company}" if company else None
            question = f"Do you know someone named {name}?"

            await self.prompt_queue.create_prompt(
                user_id=user_id,
                prompt_type=PromptType.CONFIRMATION,
                question=question,
                context=context,
                entity_id=person.get('id'),
                entity_type='Person',
                entity_name=name,
                options=[
                    {'value': 'yes', 'label': 'Yes, I know them'},
                    {'value': 'no', 'label': 'No, I don\'t recognize them'},
                    {'value': 'unsure', 'label': 'Not sure'}
                ],
                priority=1
            )
            generated += 1

            if generated >= max_prompts:
                return generated

        # Generate episode significance prompts
        for episode in low_conf['episodes'][:max_prompts - generated]:
            if episode.get('id') in existing_entity_ids:
                continue

            summary = episode.get('summary', 'This event')
            date = episode.get('date', '')

            question = f"How significant was this event: \"{summary}\"?"
            context = f"Date: {date}" if date else None

            await self.prompt_queue.create_prompt(
                user_id=user_id,
                prompt_type=PromptType.SIGNIFICANCE,
                question=question,
                context=context,
                entity_id=episode.get('id'),
                entity_type='Episode',
                entity_name=summary[:50],
                options=SIGNIFICANCE_OPTIONS,
                priority=0  # Lower priority
            )
            generated += 1

            if generated >= max_prompts:
                return generated

        return generated

    async def find_duplicates(self, user_id: str) -> List[Dict]:
        """Find potential duplicate people for disambiguation."""
        result = await self.graph.query(
            """
            MATCH (u:User {id: $user_id})-[:OWNS]->(p1:Person)
            MATCH (u)-[:OWNS]->(p2:Person)
            WHERE p1.id < p2.id 
              AND toLower(p1.canonical_name) = toLower(p2.canonical_name)
            RETURN p1.id as id1, p1.canonical_name as name1, p1.current_company as company1,
                   p2.id as id2, p2.canonical_name as name2, p2.current_company as company2
            LIMIT 10
            """,
            {'user_id': user_id}
        )
        return result

    async def generate_disambiguation_prompts(self, user_id: str) -> int:
        """Generate prompts for potential duplicates."""
        duplicates = await self.find_duplicates(user_id)
        generated = 0

        for dup in duplicates:
            name = dup.get('name1')
            company1 = dup.get('company1', 'unknown company')
            company2 = dup.get('company2', 'unknown company')

            question = f"Are '{name}' at {company1} and '{name}' at {company2} the same person?"

            await self.prompt_queue.create_prompt(
                user_id=user_id,
                prompt_type=PromptType.DISAMBIGUATION,
                question=question,
                context=f"ID1: {dup.get('id1')}, ID2: {dup.get('id2')}",
                entity_id=dup.get('id1'),
                entity_type='Person',
                entity_name=name,
                options=[
                    {'value': 'same', 'label': 'Yes, same person - merge them'},
                    {'value': 'different', 'label': 'No, different people'},
                    {'value': 'unsure', 'label': 'Not sure'}
                ],
                priority=3  # High priority for disambiguation
            )
            generated += 1

        return generated

    async def close(self):
        """Close graph connection."""
        await self.graph.close()
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create confidence scoring system that queries Neo4j for low-confidence entities.

1. Read existing code:
   - backend/graph/service.py
   - backend/services/prompt_queue.py

2. Create backend/services/confidence.py with:
   - ConfidenceScorer class
   - get_low_confidence_entities() - query Neo4j for entities below threshold
   - generate_prompts_for_low_confidence() - create prompts for low-conf entities
   - find_duplicates() - find potential duplicate people
   - generate_disambiguation_prompts() - create merge prompts
   - Relationship, significance, confirmation prompts

3. Add tests in tests/services/test_confidence.py

4. Commit: "Add confidence scoring with Neo4j queries"
```

---

### Agent 3: Prompt UI Components

**Scope:** Frontend components for prompt display and response

**Files:**
- `frontend/src/components/prompts/PromptCard.tsx` (NEW)
- `frontend/src/components/prompts/PromptQueue.tsx` (NEW)
- `frontend/src/pages/dashboard.tsx` (MODIFY)

**Deliverables:**
```tsx
// frontend/src/components/prompts/PromptCard.tsx

import { useState } from 'react'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Check, SkipForward, X } from 'lucide-react'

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
  isLoading?: boolean
}

export function PromptCard({ prompt, onRespond, onSkip, onDismiss, isLoading }: PromptCardProps) {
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

  const getTypeBadgeColor = (type: string) => {
    switch (type) {
      case 'relationship': return 'bg-blue-100 text-blue-800'
      case 'confirmation': return 'bg-green-100 text-green-800'
      case 'significance': return 'bg-purple-100 text-purple-800'
      case 'disambiguation': return 'bg-orange-100 text-orange-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  return (
    <Card className="mb-4">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">{prompt.question}</CardTitle>
          <Badge className={getTypeBadgeColor(prompt.type)}>{prompt.type}</Badge>
        </div>
        {prompt.context && (
          <p className="text-sm text-muted-foreground">{prompt.context}</p>
        )}
        {prompt.entityName && (
          <p className="text-sm font-medium">About: {prompt.entityName}</p>
        )}
      </CardHeader>

      <CardContent className="pb-2">
        {prompt.options && (
          <div className="grid grid-cols-2 gap-2 mb-3">
            {prompt.options.map((option) => (
              <Button
                key={option.value}
                variant={selectedOption === option.value ? 'default' : 'outline'}
                className="justify-start h-auto py-2"
                onClick={() => {
                  setSelectedOption(option.value)
                  setIsCustom(false)
                }}
                disabled={isLoading}
              >
                <div className="text-left">
                  <div>{option.label}</div>
                  {option.description && (
                    <div className="text-xs text-muted-foreground">{option.description}</div>
                  )}
                </div>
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
              disabled={isLoading}
            >
              Other...
            </Button>
            {isCustom && (
              <Input
                className="mt-2"
                placeholder="Enter your answer..."
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                disabled={isLoading}
              />
            )}
          </div>
        )}
      </CardContent>

      <CardFooter className="flex justify-between pt-2">
        <div className="flex gap-2">
          <Button 
            variant="ghost" 
            size="sm" 
            onClick={() => onSkip(prompt.id)}
            disabled={isLoading}
          >
            <SkipForward className="w-4 h-4 mr-1" />
            Later
          </Button>
          <Button 
            variant="ghost" 
            size="sm" 
            onClick={() => onDismiss(prompt.id)}
            disabled={isLoading}
          >
            <X className="w-4 h-4 mr-1" />
            Dismiss
          </Button>
        </div>
        <Button
          onClick={handleSubmit}
          disabled={isLoading || (!selectedOption && (!isCustom || !customInput))}
        >
          <Check className="w-4 h-4 mr-1" />
          Confirm
        </Button>
      </CardFooter>
    </Card>
  )
}
```

```tsx
// frontend/src/components/prompts/PromptQueue.tsx

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { PromptCard } from './PromptCard'
import { Loader2, RefreshCw, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'

export function PromptQueue() {
  const queryClient = useQueryClient()

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['prompts'],
    queryFn: async () => {
      const response = await api.get('/api/v1/prompts')
      return response.data
    },
    refetchInterval: 60000 // Refetch every minute
  })

  const respondMutation = useMutation({
    mutationFn: async ({ promptId, answer, customInput }: {
      promptId: string
      answer: string
      customInput?: string
    }) => {
      await api.post(`/api/v1/prompts/${promptId}/respond`, {
        answer,
        custom_input: customInput
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prompts'] })
      queryClient.invalidateQueries({ queryKey: ['memory-stats'] })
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

  const generateMutation = useMutation({
    mutationFn: async () => {
      await api.post('/api/v1/prompts/generate')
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
  const isPending = respondMutation.isPending || skipMutation.isPending || dismissMutation.isPending

  return (
    <div className="bg-card rounded-lg border p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-yellow-500" />
          Help me learn
        </h3>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={() => refetch()}>
            <RefreshCw className="w-4 h-4" />
          </Button>
          <Button 
            variant="outline" 
            size="sm" 
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
          >
            {generateMutation.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              'Find more'
            )}
          </Button>
        </div>
      </div>

      {prompts.length === 0 ? (
        <div className="text-center py-8 text-muted-foreground">
          <p>No prompts right now.</p>
          <p className="text-sm">I'll ask questions as I learn more about you.</p>
        </div>
      ) : (
        <div className="space-y-4">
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
                allowCustom: prompt.allow_custom !== false
              }}
              onRespond={(id, answer, custom) =>
                respondMutation.mutate({ promptId: id, answer, customInput: custom })
              }
              onSkip={(id) => skipMutation.mutate(id)}
              onDismiss={(id) => dismissMutation.mutate(id)}
              isLoading={isPending}
            />
          ))}
        </div>
      )}
    </div>
  )
}
```

**Dashboard Integration:**
```tsx
// Update frontend/src/pages/dashboard.tsx

import { PromptQueue } from '@/components/prompts/PromptQueue'

// In the dashboard layout:
export default function Dashboard() {
  return (
    <div className="container mx-auto py-6">
      <h1 className="text-2xl font-bold mb-6">Memory Dashboard</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Stats and main content */}
        <div className="lg:col-span-2">
          <MemoryStats />
          <RecentEpisodes />
          {/* ... other dashboard content ... */}
        </div>

        {/* Prompts sidebar */}
        <div className="lg:col-span-1">
          <PromptQueue />
        </div>
      </div>
    </div>
  )
}
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create prompt UI components for progressive capture.

1. Read existing frontend code:
   - frontend/src/components/ (component patterns)
   - frontend/src/lib/api.ts (API client)

2. Create frontend/src/components/prompts/PromptCard.tsx with:
   - Card layout for single prompt
   - Multiple choice options
   - Custom input option
   - Skip and dismiss buttons
   - Loading state handling

3. Create frontend/src/components/prompts/PromptQueue.tsx with:
   - Query for pending prompts
   - Mutations for respond/skip/dismiss
   - Generate more prompts button
   - Empty state message

4. Update frontend/src/pages/dashboard.tsx:
   - Add PromptQueue in sidebar
   - Grid layout with prompts on right

5. Commit: "Add prompt UI components and dashboard integration"
```

---

## Database Schema (Supabase Postgres)

The prompt table in Postgres:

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
CREATE INDEX idx_prompts_priority ON user_prompts(priority DESC);

ALTER TABLE user_prompts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users access own prompts" ON user_prompts
    FOR ALL USING (auth.uid() = user_id);
```

---

## Post-Completion

After all 3 agents complete:

```bash
cd ../epic-cognitive-memory

# Verify files
ls backend/services/
# Should see: prompt_queue.py, confidence.py

ls frontend/src/components/prompts/
# Should see: PromptCard.tsx, PromptQueue.tsx

# Test prompt system
uv run pytest tests/services/test_prompt_queue.py
uv run pytest tests/services/test_confidence.py

# Generate test prompts
uv run python -c "
from backend.services.confidence import ConfidenceScorer
import asyncio

async def test():
    scorer = ConfidenceScorer()
    count = await scorer.generate_prompts_for_low_confidence('test-user-id')
    print(f'Generated {count} prompts')
    await scorer.close()

asyncio.run(test())
"

# Build frontend
cd frontend && npm run build

# MVP COMPLETE!
```
