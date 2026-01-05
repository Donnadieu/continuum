# Week 5-6: Entity Extraction Agents

## Prerequisites
- Week 1-2 complete (schema models, LLM abstraction)
- Week 3-4 complete (sync services, RawArtifacts populated)

## Launch 4 Parallel Agents

---

### Agent 1: Person Extractor

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Person extraction agent that identifies people from RawArtifacts.

1. Read existing code:
   - backend/agents/llm_provider.py (LLM interface)
   - backend/db/models/entity.py (Entity model)
   - backend/db/models/raw_artifact.py
   - backend/db/models/evidence_link.py

2. Create backend/agents/extractors/__init__.py

3. Create backend/agents/extractors/person.py:

from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.agents.llm_provider import get_llm_provider, LLMProvider
from backend.db.models import Entity, EvidenceLink, RawArtifact
from backend.db.session import get_session

PERSON_EXTRACTION_PROMPT = """
Analyze the following content and extract information about people mentioned.

For each person, provide:
- name: Full name as mentioned
- email: Email address if available
- role: Their role/title if mentioned
- organization: Company/organization if mentioned
- context: How they relate to the content (sender, attendee, mentioned, etc.)
- confidence: How confident you are (0.0-1.0)

Content:
{content}

Source type: {source_type}

Return JSON array of people:
[
  {
    "name": "John Smith",
    "email": "john@example.com",
    "role": "Product Manager",
    "organization": "Acme Corp",
    "context": "email sender",
    "confidence": 0.95
  }
]

If no people found, return empty array: []
"""

class PersonExtractor:
    """Extract Person entities from RawArtifacts."""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm or get_llm_provider()

    async def extract_from_artifact(
        self,
        artifact: RawArtifact,
        user_id: UUID
    ) -> List[tuple[Entity, EvidenceLink]]:
        """
        Extract people from a single artifact.
        Returns list of (Entity, EvidenceLink) tuples.
        """
        prompt = PERSON_EXTRACTION_PROMPT.format(
            content=artifact.raw_content[:4000],  # Truncate for context
            source_type=artifact.source_type
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are an entity extraction assistant. Return only valid JSON.",
            temperature=0.1
        )

        try:
            people = json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            import re
            match = re.search(r'\[.*\]', response, re.DOTALL)
            if match:
                people = json.loads(match.group())
            else:
                return []

        results = []
        for person_data in people:
            entity = Entity(
                user_id=user_id,
                entity_type='person',
                name=person_data.get('name', 'Unknown'),
                properties={
                    'email': person_data.get('email'),
                    'role': person_data.get('role'),
                    'organization': person_data.get('organization'),
                },
                confidence=person_data.get('confidence', 0.5),
                source_type='extracted',
                created_at=datetime.utcnow()
            )

            evidence = EvidenceLink(
                user_id=user_id,
                entity_id=None,  # Set after entity is saved
                artifact_id=artifact.id,
                excerpt=self._get_excerpt(artifact.raw_content, person_data.get('name', '')),
                context=person_data.get('context', 'mentioned'),
                confidence=person_data.get('confidence', 0.5),
                created_at=datetime.utcnow()
            )

            results.append((entity, evidence))

        return results

    def _get_excerpt(self, content: str, name: str, context_chars: int = 200) -> str:
        """Extract excerpt around name mention."""
        idx = content.lower().find(name.lower())
        if idx == -1:
            return content[:context_chars]

        start = max(0, idx - context_chars // 2)
        end = min(len(content), idx + len(name) + context_chars // 2)
        return content[start:end]

    async def process_pending_artifacts(
        self,
        user_id: UUID,
        batch_size: int = 10
    ) -> int:
        """Process pending artifacts and extract people."""
        async with get_session() as session:
            # Get pending artifacts
            from sqlalchemy import select
            result = await session.execute(
                select(RawArtifact)
                .where(RawArtifact.user_id == user_id)
                .where(RawArtifact.status == 'pending')
                .limit(batch_size)
            )
            artifacts = result.scalars().all()

            total_extracted = 0
            for artifact in artifacts:
                entities_with_evidence = await self.extract_from_artifact(artifact, user_id)

                for entity, evidence in entities_with_evidence:
                    # Check for duplicate by name+email
                    existing = await self._find_existing(session, user_id, entity)
                    if existing:
                        # Update existing entity
                        evidence.entity_id = existing.id
                    else:
                        # Create new entity
                        session.add(entity)
                        await session.flush()
                        evidence.entity_id = entity.id

                    session.add(evidence)
                    total_extracted += 1

                # Mark artifact as processed
                artifact.status = 'processed'
                artifact.processed_at = datetime.utcnow()

            await session.commit()
            return total_extracted

    async def _find_existing(self, session, user_id: UUID, entity: Entity) -> Optional[Entity]:
        """Find existing entity by name or email."""
        from sqlalchemy import select, or_

        email = entity.properties.get('email')
        query = select(Entity).where(
            Entity.user_id == user_id,
            Entity.entity_type == 'person',
            or_(
                Entity.name == entity.name,
                Entity.properties['email'].astext == email if email else False
            )
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

4. Commit: "Add Person extraction agent"
```

---

### Agent 2: Relationship Extractor

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Relationship extraction agent that identifies connections between people.

1. Read existing code:
   - backend/agents/extractors/person.py (patterns)
   - backend/db/models/relationship.py

2. Create backend/agents/extractors/relationship.py:

from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.agents.llm_provider import get_llm_provider, LLMProvider
from backend.db.models import Relationship, EvidenceLink, RawArtifact, Entity
from backend.db.session import get_session

RELATIONSHIP_EXTRACTION_PROMPT = """
Analyze the following content and identify relationships between people.

Known people in user's network:
{known_people}

Content:
{content}

For each relationship, provide:
- person1: Name of first person
- person2: Name of second person
- relationship_type: colleague, friend, family, manager, report, client, vendor, etc.
- context: How the relationship is evident
- strength: strong, moderate, weak
- confidence: 0.0-1.0

Return JSON array:
[
  {
    "person1": "John Smith",
    "person2": "Jane Doe",
    "relationship_type": "colleague",
    "context": "both attended same meeting",
    "strength": "moderate",
    "confidence": 0.8
  }
]
"""

class RelationshipExtractor:
    """Extract relationships from RawArtifacts."""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm or get_llm_provider()

    async def extract_from_artifact(
        self,
        artifact: RawArtifact,
        user_id: UUID,
        known_entities: List[Entity]
    ) -> List[tuple[Relationship, EvidenceLink]]:
        """Extract relationships from artifact."""

        known_people = "\n".join([
            f"- {e.name} ({e.properties.get('email', 'no email')})"
            for e in known_entities if e.entity_type == 'person'
        ])

        prompt = RELATIONSHIP_EXTRACTION_PROMPT.format(
            known_people=known_people or "No known people yet",
            content=artifact.raw_content[:4000]
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are a relationship extraction assistant. Return only valid JSON.",
            temperature=0.1
        )

        try:
            relationships = json.loads(response)
        except json.JSONDecodeError:
            import re
            match = re.search(r'\[.*\]', response, re.DOTALL)
            if match:
                relationships = json.loads(match.group())
            else:
                return []

        results = []
        entity_map = {e.name.lower(): e for e in known_entities}

        for rel_data in relationships:
            # Find entity IDs
            entity1 = entity_map.get(rel_data.get('person1', '').lower())
            entity2 = entity_map.get(rel_data.get('person2', '').lower())

            if not entity1 or not entity2:
                continue  # Skip if entities not found

            relationship = Relationship(
                user_id=user_id,
                source_entity_id=entity1.id,
                target_entity_id=entity2.id,
                relationship_type=rel_data.get('relationship_type', 'knows'),
                properties={
                    'context': rel_data.get('context'),
                    'strength': rel_data.get('strength', 'moderate'),
                },
                confidence=rel_data.get('confidence', 0.5),
                source_type='extracted',
                created_at=datetime.utcnow()
            )

            evidence = EvidenceLink(
                user_id=user_id,
                relationship_id=None,  # Set after save
                artifact_id=artifact.id,
                excerpt=artifact.raw_content[:500],
                context=rel_data.get('context', 'relationship inferred'),
                confidence=rel_data.get('confidence', 0.5),
                created_at=datetime.utcnow()
            )

            results.append((relationship, evidence))

        return results

    async def process_artifacts(
        self,
        user_id: UUID,
        batch_size: int = 10
    ) -> int:
        """Process artifacts for relationship extraction."""
        async with get_session() as session:
            # Get known entities first
            from sqlalchemy import select
            entities_result = await session.execute(
                select(Entity).where(Entity.user_id == user_id)
            )
            known_entities = entities_result.scalars().all()

            # Get artifacts (already processed for entities)
            artifacts_result = await session.execute(
                select(RawArtifact)
                .where(RawArtifact.user_id == user_id)
                .where(RawArtifact.status == 'processed')
                .limit(batch_size)
            )
            artifacts = artifacts_result.scalars().all()

            total = 0
            for artifact in artifacts:
                rels = await self.extract_from_artifact(artifact, user_id, known_entities)
                for relationship, evidence in rels:
                    session.add(relationship)
                    await session.flush()
                    evidence.relationship_id = relationship.id
                    session.add(evidence)
                    total += 1

            await session.commit()
            return total

3. Commit: "Add Relationship extraction agent"
```

---

### Agent 3: Event Extractor

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Event extraction agent for calendar events and meetings.

1. Read existing code:
   - backend/agents/extractors/person.py (patterns)
   - backend/db/models/event.py

2. Create backend/agents/extractors/event.py:

from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.agents.llm_provider import get_llm_provider, LLMProvider
from backend.db.models import Event, EvidenceLink, RawArtifact
from backend.db.session import get_session

EVENT_EXTRACTION_PROMPT = """
Analyze the following content and extract event/meeting information.

Content:
{content}

Source type: {source_type}

For each event, provide:
- title: Event title
- event_type: meeting, call, appointment, deadline, milestone, social
- start_time: ISO datetime if available
- end_time: ISO datetime if available
- location: Physical or virtual location
- participants: List of participant names
- summary: Brief summary of what happened or will happen
- significance: major, moderate, minor
- confidence: 0.0-1.0

Return JSON array:
[
  {
    "title": "Q4 Planning Meeting",
    "event_type": "meeting",
    "start_time": "2024-01-15T14:00:00Z",
    "end_time": "2024-01-15T15:00:00Z",
    "location": "Conference Room A / Zoom",
    "participants": ["John Smith", "Jane Doe"],
    "summary": "Quarterly planning session to review goals",
    "significance": "major",
    "confidence": 0.9
  }
]
"""

class EventExtractor:
    """Extract Event entities from RawArtifacts."""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm or get_llm_provider()

    async def extract_from_artifact(
        self,
        artifact: RawArtifact,
        user_id: UUID
    ) -> List[tuple[Event, EvidenceLink]]:
        """Extract events from artifact."""

        # Calendar events have structured data
        if artifact.content_type == 'calendar_event':
            return self._extract_from_calendar(artifact, user_id)

        # For emails/other, use LLM
        prompt = EVENT_EXTRACTION_PROMPT.format(
            content=artifact.raw_content[:4000],
            source_type=artifact.source_type
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are an event extraction assistant. Return only valid JSON.",
            temperature=0.1
        )

        try:
            events = json.loads(response)
        except json.JSONDecodeError:
            import re
            match = re.search(r'\[.*\]', response, re.DOTALL)
            if match:
                events = json.loads(match.group())
            else:
                return []

        results = []
        for event_data in events:
            event = Event(
                user_id=user_id,
                title=event_data.get('title', 'Untitled Event'),
                event_type=event_data.get('event_type', 'event'),
                start_time=self._parse_datetime(event_data.get('start_time')),
                end_time=self._parse_datetime(event_data.get('end_time')),
                location=event_data.get('location'),
                description=event_data.get('summary'),
                participants=event_data.get('participants', []),
                significance_score=self._significance_to_score(event_data.get('significance')),
                confidence=event_data.get('confidence', 0.5),
                source_type='extracted',
                created_at=datetime.utcnow()
            )

            evidence = EvidenceLink(
                user_id=user_id,
                event_id=None,
                artifact_id=artifact.id,
                excerpt=artifact.raw_content[:500],
                context='event extracted',
                confidence=event_data.get('confidence', 0.5),
                created_at=datetime.utcnow()
            )

            results.append((event, evidence))

        return results

    def _extract_from_calendar(
        self,
        artifact: RawArtifact,
        user_id: UUID
    ) -> List[tuple[Event, EvidenceLink]]:
        """Extract event from structured calendar data."""
        meta = artifact.metadata or {}

        # Parse attendees
        participants = [a.get('name') or a.get('email') for a in meta.get('attendees', [])]

        event = Event(
            user_id=user_id,
            title=meta.get('summary', 'Calendar Event'),
            event_type='meeting' if participants else 'event',
            start_time=self._parse_calendar_time(meta.get('start')),
            end_time=self._parse_calendar_time(meta.get('end')),
            location=meta.get('location'),
            description=meta.get('description'),
            participants=participants,
            significance_score=0.5,  # Default, can be updated by user
            confidence=0.95,  # High confidence from structured data
            source_type='extracted',
            created_at=datetime.utcnow()
        )

        evidence = EvidenceLink(
            user_id=user_id,
            event_id=None,
            artifact_id=artifact.id,
            excerpt=f"Calendar event: {meta.get('summary')}",
            context='calendar sync',
            confidence=0.95,
            created_at=datetime.utcnow()
        )

        return [(event, evidence)]

    def _parse_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        except:
            return None

    def _parse_calendar_time(self, time_obj: Optional[dict]) -> Optional[datetime]:
        if not time_obj:
            return None
        dt_str = time_obj.get('dateTime') or time_obj.get('date')
        return self._parse_datetime(dt_str)

    def _significance_to_score(self, sig: Optional[str]) -> float:
        return {'major': 0.9, 'moderate': 0.5, 'minor': 0.2}.get(sig, 0.5)

3. Commit: "Add Event extraction agent"
```

---

### Agent 4: Fact Extractor (Semantic Knowledge)

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Fact extraction agent for semantic knowledge.

1. Read existing code:
   - backend/agents/extractors/person.py (patterns)
   - backend/db/models/semantic.py

2. Create backend/agents/extractors/fact.py:

from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.agents.llm_provider import get_llm_provider, LLMProvider
from backend.db.models import SemanticKnowledge, EvidenceLink, RawArtifact
from backend.db.session import get_session

FACT_EXTRACTION_PROMPT = """
Analyze the following content and extract factual knowledge that would be useful to remember about the user.

Focus on:
- Skills and expertise the user demonstrates
- Projects they're working on
- Topics they discuss frequently
- Decisions or preferences mentioned
- Professional or personal facts

Content:
{content}

For each fact, provide:
- domain: technology, business, personal, health, finance, etc.
- topic: Specific topic within domain
- fact: The knowledge statement
- fact_type: definition, relationship, procedure, preference, skill
- confidence: 0.0-1.0

Return JSON array:
[
  {
    "domain": "technology",
    "topic": "Python",
    "fact": "User is proficient in Python and uses it for data analysis",
    "fact_type": "skill",
    "confidence": 0.85
  }
]
"""

class FactExtractor:
    """Extract semantic knowledge from RawArtifacts."""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm or get_llm_provider()

    async def extract_from_artifact(
        self,
        artifact: RawArtifact,
        user_id: UUID
    ) -> List[tuple[SemanticKnowledge, EvidenceLink]]:
        """Extract facts from artifact."""

        prompt = FACT_EXTRACTION_PROMPT.format(
            content=artifact.raw_content[:4000]
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are a knowledge extraction assistant. Extract facts about the user. Return only valid JSON.",
            temperature=0.1
        )

        try:
            facts = json.loads(response)
        except json.JSONDecodeError:
            import re
            match = re.search(r'\[.*\]', response, re.DOTALL)
            if match:
                facts = json.loads(match.group())
            else:
                return []

        results = []
        for fact_data in facts:
            knowledge = SemanticKnowledge(
                user_id=user_id,
                domain=fact_data.get('domain', 'general'),
                topic=fact_data.get('topic', 'unknown'),
                fact=fact_data.get('fact', ''),
                fact_type=fact_data.get('fact_type', 'fact'),
                confidence=fact_data.get('confidence', 0.5),
                source_type='extracted',
                is_verified=False,
                created_at=datetime.utcnow()
            )

            evidence = EvidenceLink(
                user_id=user_id,
                semantic_knowledge_id=None,
                artifact_id=artifact.id,
                excerpt=self._find_excerpt(artifact.raw_content, fact_data.get('fact', '')),
                context='fact extraction',
                confidence=fact_data.get('confidence', 0.5),
                created_at=datetime.utcnow()
            )

            results.append((knowledge, evidence))

        return results

    def _find_excerpt(self, content: str, fact: str, max_len: int = 300) -> str:
        """Find relevant excerpt that supports the fact."""
        # Simple approach: find keywords from fact in content
        words = fact.lower().split()
        best_idx = 0
        best_score = 0

        for i in range(0, len(content) - max_len, 50):
            chunk = content[i:i+max_len].lower()
            score = sum(1 for w in words if w in chunk)
            if score > best_score:
                best_score = score
                best_idx = i

        return content[best_idx:best_idx+max_len]

    async def process_artifacts(
        self,
        user_id: UUID,
        batch_size: int = 10
    ) -> int:
        """Process artifacts for fact extraction."""
        async with get_session() as session:
            from sqlalchemy import select

            artifacts_result = await session.execute(
                select(RawArtifact)
                .where(RawArtifact.user_id == user_id)
                .where(RawArtifact.status == 'processed')
                .limit(batch_size)
            )
            artifacts = artifacts_result.scalars().all()

            total = 0
            for artifact in artifacts:
                knowledge_items = await self.extract_from_artifact(artifact, user_id)
                for knowledge, evidence in knowledge_items:
                    # Check for duplicate facts
                    existing = await self._find_similar(session, user_id, knowledge)
                    if existing:
                        # Reinforce existing knowledge
                        existing.access_count += 1
                        existing.confidence = min(1.0, existing.confidence + 0.05)
                    else:
                        session.add(knowledge)
                        await session.flush()
                        evidence.semantic_knowledge_id = knowledge.id
                        session.add(evidence)
                        total += 1

            await session.commit()
            return total

    async def _find_similar(self, session, user_id: UUID, knowledge: SemanticKnowledge):
        """Find similar existing knowledge."""
        from sqlalchemy import select, and_

        result = await session.execute(
            select(SemanticKnowledge).where(
                and_(
                    SemanticKnowledge.user_id == user_id,
                    SemanticKnowledge.domain == knowledge.domain,
                    SemanticKnowledge.topic == knowledge.topic
                )
            )
        )
        return result.scalar_one_or_none()

3. Commit: "Add Fact extraction agent"
```

---

## Post-Completion

```bash
# Test extractors
uv run pytest tests/agents/extractors/

# Run extraction pipeline on existing artifacts
uv run python -c "
from backend.agents.extractors.person import PersonExtractor
import asyncio

async def test():
    extractor = PersonExtractor()
    # Test with sample user
    count = await extractor.process_pending_artifacts(user_id)
    print(f'Extracted {count} people')

asyncio.run(test())
"
```
