# Week 5-6: Entity Extraction Agents

## Prerequisites
- Week 1-2 complete (schemas, storage service, Neo4j service)
- Week 3-4 complete (sync services, raw JSON files in Storage)

## Infrastructure

**Read From:** Supabase Storage (`users/{user_id}/raw/`)
**Write To:** Supabase Storage (`users/{user_id}/memories/`) + Neo4j index
**Provenance:** Create Evidence and Claim records as JSON files

---

## Launch 4 Parallel Agents

---

### Agent 1: Person Extractor

**Scope:** Extract Person entities from raw artifacts and store as canonical JSON with Neo4j indexing

**Files:**
- `backend/extractors/__init__.py` (NEW)
- `backend/extractors/person.py` (NEW)

**Deliverables:**
```python
from typing import List, Optional, Dict, Any
from datetime import datetime
import json

from backend.llm.provider import get_llm_provider, LLMProvider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn, CanonicalRecord
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.claim import ClaimRecord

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
    """Extract Person entities from raw artifacts in canonical storage."""

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        storage: Optional[StorageService] = None,
        graph: Optional[Neo4jService] = None
    ):
        self.llm = llm or get_llm_provider()
        self.storage = storage or get_storage_service()
        self.graph = graph

    async def extract_from_raw(
        self,
        user_id: str,
        raw_data: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """
        Extract people from raw artifact JSON.
        Returns list of storage paths for created records.
        """
        content = raw_data.get('raw_content', '')[:4000]
        source_type = raw_data.get('source_type', 'unknown')

        prompt = PERSON_EXTRACTION_PROMPT.format(
            content=content,
            source_type=source_type
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are an entity extraction assistant. Return only valid JSON.",
            temperature=0.1
        )

        try:
            people = json.loads(response)
        except json.JSONDecodeError:
            import re
            match = re.search(r'\[.*\]', response, re.DOTALL)
            if match:
                people = json.loads(match.group())
            else:
                return []

        results = []
        for person_data in people:
            paths = await self._create_person_with_provenance(
                user_id, person_data, raw_data
            )
            results.append(paths)

        return results

    async def _create_person_with_provenance(
        self,
        user_id: str,
        person_data: Dict,
        raw_data: Dict
    ) -> Dict[str, str]:
        """Create Person, Evidence, and Claim records."""
        now = datetime.utcnow().isoformat()
        
        # Check for existing person by email
        email = person_data.get('email')
        if email and self.graph:
            existing = await self.graph.query(
                "MATCH (p:Person {user_id: $user_id}) WHERE $email IN p.emails RETURN p.id as id",
                {'user_id': user_id, 'email': email}
            )
            if existing:
                # TODO: Merge with existing person
                pass

        # Create Person record
        person_id = create_urn('person')
        person_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Person',
            '@id': person_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'canonical_name': person_data.get('name', 'Unknown'),
            'aliases': [],
            'emails': [email] if email else [],
            'phones': [],
            'current_company': person_data.get('organization'),
            'current_title': person_data.get('role'),
            'properties': {},
            'claims': [],
            'evidence': [],
            'embedding': None
        }

        # Create Evidence record
        evidence_id = create_urn('evidence')
        evidence_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Evidence',
            '@id': evidence_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'source_type': raw_data.get('source_type'),
            'source_integration': 'google',
            'source_id': raw_data.get('source_id'),
            'raw_data_ref': raw_data.get('@id'),
            'extracted_text': self._get_excerpt(
                raw_data.get('raw_content', ''),
                person_data.get('name', '')
            ),
            'occurred_at': raw_data.get('fetched_at', now),
            'metadata': {'context': person_data.get('context')}
        }

        # Create Claim record
        claim_id = create_urn('claim')
        claim_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Claim',
            '@id': claim_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'claim_type': 'fact',
            'subject_type': 'Person',
            'subject_id': person_id,
            'claim_text': f"{person_data.get('name')} exists as a contact",
            'confidence': person_data.get('confidence', 0.5),
            'verification_status': 'inferred',
            'evidence': [{'@ref': evidence_id, 'confidence': person_data.get('confidence', 0.5)}],
            'inference_chain': f"Extracted from {raw_data.get('source_type')}"
        }

        # Link evidence and claim to person
        person_record['evidence'].append({'@ref': evidence_id, 'type': raw_data.get('source_type')})
        person_record['claims'].append({'@ref': claim_id})

        # Write to storage
        person_path = await self.storage.write_raw_data(
            user_id, 'person', person_id.split(':')[-1], person_record
        )
        evidence_path = await self.storage.write_raw_data(
            user_id, 'evidence', evidence_id.split(':')[-1], evidence_record
        )
        claim_path = await self.storage.write_raw_data(
            user_id, 'claim', claim_id.split(':')[-1], claim_record
        )

        # Index in Neo4j
        if self.graph:
            await self.graph.index_record_dict(user_id, 'Person', person_record)

        return {
            'person': person_path,
            'evidence': evidence_path,
            'claim': claim_path
        }

    def _get_excerpt(self, content: str, name: str, context_chars: int = 200) -> str:
        """Extract excerpt around name mention."""
        idx = content.lower().find(name.lower())
        if idx == -1:
            return content[:context_chars]

        start = max(0, idx - context_chars // 2)
        end = min(len(content), idx + len(name) + context_chars // 2)
        return content[start:end]

    async def process_pending_raw_files(
        self,
        user_id: str,
        batch_size: int = 10
    ) -> int:
        """Process raw artifact files and extract people."""
        # List raw files
        raw_paths = await self.storage.list_memories(user_id, 'raw/email')
        raw_paths += await self.storage.list_memories(user_id, 'raw/contact')

        total_extracted = 0
        for path in raw_paths[:batch_size]:
            # Read raw file
            raw_data = await self.storage.read_raw_file(user_id, path)
            if not raw_data:
                continue

            # Skip if already processed
            if raw_data.get('status') == 'processed':
                continue

            # Extract people
            results = await self.extract_from_raw(user_id, raw_data)
            total_extracted += len(results)

            # Mark as processed
            raw_data['status'] = 'processed'
            raw_data['processed_at'] = datetime.utcnow().isoformat()
            await self.storage.write_raw_data(
                user_id,
                raw_data.get('source_type', 'unknown'),
                raw_data.get('source_id'),
                raw_data
            )

        return total_extracted
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Person extraction agent that reads from canonical storage and writes extracted entities back.

1. Read existing code:
   - backend/llm/provider.py (LLM interface)
   - backend/storage/interface.py (storage service)
   - backend/graph/service.py (Neo4j service)
   - backend/memory/schemas/base.py (canonical records)

2. Create backend/extractors/__init__.py

3. Create backend/extractors/person.py with:
   - PersonExtractor class
   - extract_from_raw() - extract people from raw JSON
   - _create_person_with_provenance() - create Person + Evidence + Claim records
   - _get_excerpt() - extract relevant text excerpt
   - process_pending_raw_files() - batch process raw files
   - Write Person, Evidence, Claim as JSON files to storage
   - Index Person in Neo4j

4. Add tests in tests/extractors/test_person.py

5. Commit: "Add Person extraction agent with canonical storage"
```

---

### Agent 2: Relationship Extractor

**Scope:** Extract relationships between people and store as canonical JSON

**Files:**
- `backend/extractors/relationship.py` (NEW)

**Deliverables:**
```python
from typing import List, Optional, Dict, Any
from datetime import datetime
import json

from backend.llm.provider import get_llm_provider, LLMProvider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn

RELATIONSHIP_EXTRACTION_PROMPT = """
Analyze the following content and identify relationships between the user and people mentioned.

Known people in user's network:
{known_people}

Content:
{content}

For each relationship, provide:
- person_name: Name of the person
- relationship_type: colleague, friend, family, manager, report, client, vendor, acquaintance
- relationship_subtype: More specific type if applicable
- trust_level: high, medium, low, unknown
- emotional_valence: positive, negative, neutral, complicated
- how_met: How the user knows this person (if evident)
- context: Evidence for this relationship
- confidence: 0.0-1.0

Return JSON array:
[
  {
    "person_name": "John Smith",
    "relationship_type": "colleague",
    "relationship_subtype": "collaborator",
    "trust_level": "high",
    "emotional_valence": "positive",
    "how_met": "work project",
    "context": "frequently collaborates on projects",
    "confidence": 0.85
  }
]
"""

class RelationshipExtractor:
    """Extract Relationship records from raw artifacts."""

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        storage: Optional[StorageService] = None,
        graph: Optional[Neo4jService] = None
    ):
        self.llm = llm or get_llm_provider()
        self.storage = storage or get_storage_service()
        self.graph = graph

    async def extract_from_raw(
        self,
        user_id: str,
        raw_data: Dict[str, Any],
        known_people: List[Dict] = None
    ) -> List[Dict[str, str]]:
        """Extract relationships from raw artifact."""
        content = raw_data.get('raw_content', '')[:4000]

        # Format known people for context
        people_context = ""
        if known_people:
            people_context = "\n".join([
                f"- {p.get('canonical_name')} ({p.get('current_company', 'unknown org')})"
                for p in known_people[:20]
            ])
        else:
            people_context = "(No known people yet)"

        prompt = RELATIONSHIP_EXTRACTION_PROMPT.format(
            known_people=people_context,
            content=content
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are a relationship analysis assistant. Return only valid JSON.",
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
        for rel_data in relationships:
            paths = await self._create_relationship_with_provenance(
                user_id, rel_data, raw_data
            )
            if paths:
                results.append(paths)

        return results

    async def _create_relationship_with_provenance(
        self,
        user_id: str,
        rel_data: Dict,
        raw_data: Dict
    ) -> Optional[Dict[str, str]]:
        """Create Relationship record with evidence."""
        now = datetime.utcnow().isoformat()
        person_name = rel_data.get('person_name')

        # Find the person in graph
        person_id = None
        if self.graph:
            result = await self.graph.query(
                """
                MATCH (p:Person {user_id: $user_id})
                WHERE toLower(p.canonical_name) CONTAINS toLower($name)
                RETURN p.id as id
                LIMIT 1
                """,
                {'user_id': user_id, 'name': person_name}
            )
            if result:
                person_id = result[0].get('id')

        if not person_id:
            # Person not found, skip relationship
            return None

        # Create Relationship record
        relationship_id = create_urn('relationship')
        relationship_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Relationship',
            '@id': relationship_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'person': {'@ref': person_id},
            'relationship_type': rel_data.get('relationship_type', 'acquaintance'),
            'relationship_subtype': rel_data.get('relationship_subtype'),
            'trust_level': rel_data.get('trust_level', 'unknown'),
            'emotional_valence': rel_data.get('emotional_valence', 'neutral'),
            'how_met': rel_data.get('how_met'),
            'how_met_episode': None,
            'first_interaction_date': None,
            'last_interaction_date': raw_data.get('fetched_at'),
            'interaction_count': 1,
            'shared_contexts': [],
            'confidence': rel_data.get('confidence', 0.5),
            'is_verified': False,
            'claims': [],
            'evidence': []
        }

        # Create Evidence record
        evidence_id = create_urn('evidence')
        evidence_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Evidence',
            '@id': evidence_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'source_type': raw_data.get('source_type'),
            'source_integration': 'google',
            'source_id': raw_data.get('source_id'),
            'raw_data_ref': raw_data.get('@id'),
            'extracted_text': rel_data.get('context', ''),
            'occurred_at': raw_data.get('fetched_at', now),
            'metadata': {}
        }

        # Link evidence to relationship
        relationship_record['evidence'].append({
            '@ref': evidence_id,
            'type': raw_data.get('source_type')
        })

        # Write to storage
        rel_path = await self.storage.write_raw_data(
            user_id, 'relationship', relationship_id.split(':')[-1], relationship_record
        )
        ev_path = await self.storage.write_raw_data(
            user_id, 'evidence', evidence_id.split(':')[-1], evidence_record
        )

        # Index in Neo4j with edge
        if self.graph:
            await self.graph.index_relationship(
                user_id,
                person_id,
                relationship_record['relationship_type'],
                {
                    'trust_level': relationship_record['trust_level'],
                    'confidence': relationship_record['confidence'],
                    'is_verified': False
                }
            )

        return {'relationship': rel_path, 'evidence': ev_path}

    async def process_for_user(self, user_id: str, batch_size: int = 10) -> int:
        """Process raw files and extract relationships."""
        # Get known people from graph
        known_people = []
        if self.graph:
            result = await self.graph.query(
                "MATCH (p:Person {user_id: $user_id}) RETURN p",
                {'user_id': user_id}
            )
            known_people = [r.get('p') for r in result]

        # List raw files
        raw_paths = await self.storage.list_memories(user_id, 'raw/email')

        total = 0
        for path in raw_paths[:batch_size]:
            raw_data = await self.storage.read_raw_file(user_id, path)
            if not raw_data:
                continue

            results = await self.extract_from_raw(user_id, raw_data, known_people)
            total += len(results)

        return total
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Relationship extraction agent that identifies connections between the user and people.

1. Read existing code:
   - backend/extractors/person.py (patterns)
   - backend/storage/interface.py
   - backend/graph/service.py

2. Create backend/extractors/relationship.py with:
   - RelationshipExtractor class
   - extract_from_raw() - extract relationships from raw JSON
   - _create_relationship_with_provenance() - create Relationship + Evidence records
   - process_for_user() - batch process for a user
   - Uses known people from Neo4j for context
   - Creates KNOWS edges in Neo4j

3. Add tests in tests/extractors/test_relationship.py

4. Commit: "Add Relationship extraction agent"
```

---

### Agent 3: Event Extractor

**Scope:** Extract Episode/Event records from calendar and email data

**Files:**
- `backend/extractors/event.py` (NEW)

**Deliverables:**
```python
from typing import List, Optional, Dict, Any
from datetime import datetime
import json

from backend.llm.provider import get_llm_provider, LLMProvider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn

EVENT_EXTRACTION_PROMPT = """
Analyze the following content and extract any significant events or episodes.

Content:
{content}

Source type: {source_type}

For each event, provide:
- event_type: meeting, conversation, milestone, experience
- summary: Brief description of the event
- occurred_at: When it happened (ISO format if available)
- location: Where it happened
- location_type: physical, virtual, unknown
- participants: List of people involved
- significance: major, moderate, minor
- emotional_valence: positive, negative, neutral, mixed
- confidence: 0.0-1.0

Return JSON array:
[
  {
    "event_type": "meeting",
    "summary": "Project kickoff meeting for Atlas initiative",
    "occurred_at": "2024-12-15T14:00:00Z",
    "location": "Conference Room A",
    "location_type": "physical",
    "participants": ["John Smith", "Jane Doe"],
    "significance": "major",
    "emotional_valence": "positive",
    "confidence": 0.9
  }
]
"""

class EventExtractor:
    """Extract Episode records from raw artifacts."""

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        storage: Optional[StorageService] = None,
        graph: Optional[Neo4jService] = None
    ):
        self.llm = llm or get_llm_provider()
        self.storage = storage or get_storage_service()
        self.graph = graph

    async def extract_from_raw(
        self,
        user_id: str,
        raw_data: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """Extract events from raw artifact."""
        source_type = raw_data.get('source_type', 'unknown')

        # Calendar events have structured data
        if source_type == 'google_calendar':
            return await self._extract_from_calendar(user_id, raw_data)

        # Use LLM for unstructured content
        return await self._extract_with_llm(user_id, raw_data)

    async def _extract_from_calendar(
        self,
        user_id: str,
        raw_data: Dict
    ) -> List[Dict[str, str]]:
        """Extract event from calendar data (structured)."""
        meta = raw_data.get('metadata', {})
        now = datetime.utcnow().isoformat()

        # Parse participants
        participants = []
        for attendee in meta.get('attendees', []):
            name = attendee.get('name') or attendee.get('email', '').split('@')[0]
            participants.append({
                'name': name,
                'email': attendee.get('email'),
                'role': 'organizer' if attendee.get('organizer') else 'attendee'
            })

        # Create Episode record
        episode_id = create_urn('episode')
        episode_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Episode',
            '@id': episode_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'episode_type': 'meeting',
            'occurred_at': self._parse_calendar_time(meta.get('start')),
            'occurred_at_precision': 'exact',
            'location': meta.get('location'),
            'location_type': 'virtual' if 'zoom' in (meta.get('location') or '').lower() or 'meet' in (meta.get('location') or '').lower() else 'physical',
            'summary': meta.get('summary', 'Untitled event'),
            'detailed_narrative': meta.get('description'),
            'participants': [],
            'emotional_valence': None,
            'significance_score': 0.5,
            'claims': [],
            'evidence': [],
            'embedding': None
        }

        # Create Evidence record
        evidence_id = create_urn('evidence')
        evidence_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Evidence',
            '@id': evidence_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'source_type': 'calendar',
            'source_integration': 'google',
            'source_id': raw_data.get('source_id'),
            'raw_data_ref': raw_data.get('@id'),
            'extracted_text': f"Calendar event: {meta.get('summary')}",
            'occurred_at': episode_record['occurred_at'],
            'metadata': {'html_link': meta.get('html_link')}
        }

        episode_record['evidence'].append({
            '@ref': evidence_id,
            'type': 'calendar'
        })

        # Write to storage
        ep_path = await self.storage.write_raw_data(
            user_id, 'episode', episode_id.split(':')[-1], episode_record
        )
        ev_path = await self.storage.write_raw_data(
            user_id, 'evidence', evidence_id.split(':')[-1], evidence_record
        )

        # Index in Neo4j
        if self.graph:
            await self.graph.index_record_dict(user_id, 'Episode', episode_record)

            # Link participants
            for p in participants:
                person_result = await self.graph.query(
                    """
                    MATCH (p:Person {user_id: $user_id})
                    WHERE $email IN p.emails OR toLower(p.canonical_name) CONTAINS toLower($name)
                    RETURN p.id as id
                    LIMIT 1
                    """,
                    {'user_id': user_id, 'email': p.get('email'), 'name': p.get('name')}
                )
                if person_result:
                    await self.graph.create_relationship(
                        person_result[0]['id'],
                        episode_id,
                        'PARTICIPATED_IN',
                        {'role': p.get('role')}
                    )

        return [{'episode': ep_path, 'evidence': ev_path}]

    async def _extract_with_llm(
        self,
        user_id: str,
        raw_data: Dict
    ) -> List[Dict[str, str]]:
        """Extract events using LLM for unstructured content."""
        content = raw_data.get('raw_content', '')[:4000]
        source_type = raw_data.get('source_type', 'unknown')

        prompt = EVENT_EXTRACTION_PROMPT.format(
            content=content,
            source_type=source_type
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
            paths = await self._create_episode_from_llm(user_id, event_data, raw_data)
            results.append(paths)

        return results

    async def _create_episode_from_llm(
        self,
        user_id: str,
        event_data: Dict,
        raw_data: Dict
    ) -> Dict[str, str]:
        """Create Episode from LLM extraction."""
        now = datetime.utcnow().isoformat()

        episode_id = create_urn('episode')
        episode_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Episode',
            '@id': episode_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'episode_type': event_data.get('event_type', 'experience'),
            'occurred_at': event_data.get('occurred_at', now),
            'occurred_at_precision': 'approximate',
            'location': event_data.get('location'),
            'location_type': event_data.get('location_type', 'unknown'),
            'summary': event_data.get('summary', ''),
            'detailed_narrative': None,
            'participants': [],
            'emotional_valence': event_data.get('emotional_valence'),
            'significance_score': self._significance_to_score(event_data.get('significance')),
            'claims': [],
            'evidence': [],
            'embedding': None
        }

        evidence_id = create_urn('evidence')
        evidence_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Evidence',
            '@id': evidence_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'source_type': raw_data.get('source_type'),
            'source_integration': 'google',
            'source_id': raw_data.get('source_id'),
            'raw_data_ref': raw_data.get('@id'),
            'extracted_text': event_data.get('summary', ''),
            'occurred_at': event_data.get('occurred_at', now),
            'metadata': {}
        }

        episode_record['evidence'].append({'@ref': evidence_id, 'type': raw_data.get('source_type')})

        ep_path = await self.storage.write_raw_data(
            user_id, 'episode', episode_id.split(':')[-1], episode_record
        )
        ev_path = await self.storage.write_raw_data(
            user_id, 'evidence', evidence_id.split(':')[-1], evidence_record
        )

        if self.graph:
            await self.graph.index_record_dict(user_id, 'Episode', episode_record)

        return {'episode': ep_path, 'evidence': ev_path}

    def _parse_calendar_time(self, time_obj: Optional[Dict]) -> Optional[str]:
        if not time_obj:
            return None
        return time_obj.get('dateTime') or time_obj.get('date')

    def _significance_to_score(self, sig: Optional[str]) -> float:
        return {'major': 0.9, 'moderate': 0.5, 'minor': 0.2}.get(sig or '', 0.5)

    async def process_calendar_files(self, user_id: str, batch_size: int = 20) -> int:
        """Process calendar raw files."""
        raw_paths = await self.storage.list_memories(user_id, 'raw/calendar')

        total = 0
        for path in raw_paths[:batch_size]:
            raw_data = await self.storage.read_raw_file(user_id, path)
            if not raw_data or raw_data.get('status') == 'processed':
                continue

            results = await self.extract_from_raw(user_id, raw_data)
            total += len(results)

            raw_data['status'] = 'processed'
            await self.storage.write_raw_data(
                user_id,
                raw_data.get('source_type'),
                raw_data.get('source_id'),
                raw_data
            )

        return total
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Event extraction agent that creates Episode records from calendar and email data.

1. Read existing code:
   - backend/extractors/person.py (patterns)
   - backend/storage/interface.py
   - backend/graph/service.py

2. Create backend/extractors/event.py with:
   - EventExtractor class
   - extract_from_raw() - route to structured or LLM extraction
   - _extract_from_calendar() - structured extraction from calendar JSON
   - _extract_with_llm() - LLM extraction for unstructured content
   - _create_episode_from_llm() - create Episode record
   - process_calendar_files() - batch process calendar files
   - Create PARTICIPATED_IN edges in Neo4j

3. Add tests in tests/extractors/test_event.py

4. Commit: "Add Event extraction agent"
```

---

### Agent 4: Fact Extractor (Semantic Knowledge)

**Scope:** Extract semantic knowledge facts from content

**Files:**
- `backend/extractors/fact.py` (NEW)

**Deliverables:**
```python
from typing import List, Optional, Dict, Any
from datetime import datetime
import json

from backend.llm.provider import get_llm_provider, LLMProvider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn

FACT_EXTRACTION_PROMPT = """
Analyze the following content and extract factual knowledge about the user.

Focus on:
- Skills and expertise demonstrated
- Projects being worked on
- Topics discussed frequently
- Preferences mentioned
- Professional or personal facts

Content:
{content}

For each fact, provide:
- domain: technology, business, personal, health, finance, etc.
- topic: Specific topic within domain
- fact: The knowledge statement (about the user)
- fact_type: skill, preference, project, relationship, experience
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

Only extract facts about the USER, not about other people.
If no relevant facts, return empty array: []
"""

class FactExtractor:
    """Extract semantic knowledge from raw artifacts."""

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        storage: Optional[StorageService] = None,
        graph: Optional[Neo4jService] = None
    ):
        self.llm = llm or get_llm_provider()
        self.storage = storage or get_storage_service()
        self.graph = graph

    async def extract_from_raw(
        self,
        user_id: str,
        raw_data: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """Extract facts from raw artifact."""
        content = raw_data.get('raw_content', '')[:4000]

        prompt = FACT_EXTRACTION_PROMPT.format(content=content)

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
            paths = await self._create_knowledge_with_provenance(
                user_id, fact_data, raw_data
            )
            results.append(paths)

        return results

    async def _create_knowledge_with_provenance(
        self,
        user_id: str,
        fact_data: Dict,
        raw_data: Dict
    ) -> Dict[str, str]:
        """Create SemanticKnowledge record with evidence."""
        now = datetime.utcnow().isoformat()

        # Check for similar existing knowledge
        if self.graph:
            existing = await self.graph.query(
                """
                MATCH (k:SemanticKnowledge {user_id: $user_id, domain: $domain, topic: $topic})
                RETURN k.id as id, k.access_count as count, k.confidence as conf
                LIMIT 1
                """,
                {
                    'user_id': user_id,
                    'domain': fact_data.get('domain'),
                    'topic': fact_data.get('topic')
                }
            )
            if existing:
                # Reinforce existing knowledge
                await self.graph.query(
                    """
                    MATCH (k:SemanticKnowledge {id: $id})
                    SET k.access_count = k.access_count + 1,
                        k.confidence = CASE WHEN k.confidence < 0.95 THEN k.confidence + 0.05 ELSE k.confidence END,
                        k.last_accessed_at = $now
                    """,
                    {'id': existing[0]['id'], 'now': now}
                )
                return {'reinforced': existing[0]['id']}

        # Create new SemanticKnowledge record
        knowledge_id = create_urn('semantic-knowledge')
        knowledge_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'SemanticKnowledge',
            '@id': knowledge_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'domain': fact_data.get('domain', 'general'),
            'topic': fact_data.get('topic', 'unknown'),
            'fact': fact_data.get('fact', ''),
            'fact_type': fact_data.get('fact_type', 'fact'),
            'confidence': fact_data.get('confidence', 0.5),
            'source_type': 'extracted',
            'is_verified': False,
            'related_knowledge': [],
            'last_accessed_at': now,
            'access_count': 1,
            'claims': [],
            'evidence': [],
            'embedding': None
        }

        # Create Evidence record
        evidence_id = create_urn('evidence')
        evidence_record = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'Evidence',
            '@id': evidence_id,
            'user_id': user_id,
            'created_at': now,
            'updated_at': now,
            'version': 1,
            'source_type': raw_data.get('source_type'),
            'source_integration': 'google',
            'source_id': raw_data.get('source_id'),
            'raw_data_ref': raw_data.get('@id'),
            'extracted_text': self._find_excerpt(
                raw_data.get('raw_content', ''),
                fact_data.get('fact', '')
            ),
            'occurred_at': raw_data.get('fetched_at', now),
            'metadata': {}
        }

        knowledge_record['evidence'].append({
            '@ref': evidence_id,
            'type': raw_data.get('source_type')
        })

        # Write to storage
        k_path = await self.storage.write_raw_data(
            user_id, 'semantic-knowledge', knowledge_id.split(':')[-1], knowledge_record
        )
        ev_path = await self.storage.write_raw_data(
            user_id, 'evidence', evidence_id.split(':')[-1], evidence_record
        )

        # Index in Neo4j
        if self.graph:
            await self.graph.index_record_dict(user_id, 'SemanticKnowledge', knowledge_record)

        return {'knowledge': k_path, 'evidence': ev_path}

    def _find_excerpt(self, content: str, fact: str, max_len: int = 300) -> str:
        """Find relevant excerpt that supports the fact."""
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
        user_id: str,
        batch_size: int = 10
    ) -> int:
        """Process raw artifacts for fact extraction."""
        raw_paths = await self.storage.list_memories(user_id, 'raw/email')

        total = 0
        for path in raw_paths[:batch_size]:
            raw_data = await self.storage.read_raw_file(user_id, path)
            if not raw_data:
                continue

            results = await self.extract_from_raw(user_id, raw_data)
            total += len(results)

        return total
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Fact extraction agent for semantic knowledge.

1. Read existing code:
   - backend/extractors/person.py (patterns)
   - backend/storage/interface.py
   - backend/graph/service.py
   - backend/memory/schemas/semantic.py

2. Create backend/extractors/fact.py with:
   - FactExtractor class
   - extract_from_raw() - extract facts from raw JSON
   - _create_knowledge_with_provenance() - create SemanticKnowledge + Evidence
   - _find_excerpt() - find supporting text
   - process_artifacts() - batch process
   - Reinforce existing knowledge if similar fact found
   - Index in Neo4j

3. Add tests in tests/extractors/test_fact.py

4. Commit: "Add Fact extraction agent"
```

---

## Post-Completion

After all 4 agents complete:

```bash
cd ../epic-cognitive-memory

# Verify extractors created
ls backend/extractors/
# Should see: __init__.py, person.py, relationship.py, event.py, fact.py

# Test extractors
uv run pytest tests/extractors/

# Test extraction pipeline
uv run python -c "
from backend.extractors.person import PersonExtractor
from backend.storage import get_storage_service
import asyncio

async def test():
    extractor = PersonExtractor()
    storage = get_storage_service()
    # Test with sample user
    count = await extractor.process_pending_raw_files('test-user-id')
    print(f'Extracted {count} people')

asyncio.run(test())
"

# Merge and continue to Week 7-8
```
