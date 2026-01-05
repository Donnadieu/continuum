# Week 7-8: Query Interface & API

## Prerequisites
- Week 1-6 complete (schema, sync, extraction all working)
- Entities populated in database

## Launch 4 Parallel Agents

---

### Agent 1: Retrieval Orchestrator

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create retrieval orchestrator for evidence-backed query responses.

1. Read existing code:
   - backend/agents/llm_provider.py
   - backend/db/models/ (all entity models)

2. Create backend/agents/retriever.py:

from typing import List, Optional, Dict, Any
from uuid import UUID
from dataclasses import dataclass
import json

from backend.agents.llm_provider import get_llm_provider, LLMProvider
from backend.db.session import get_session
from backend.db.models import Entity, Relationship, Event, SemanticKnowledge, EvidenceLink, RawArtifact

@dataclass
class Citation:
    """A citation to source evidence."""
    source_type: str
    source_id: str
    excerpt: str
    confidence: float

@dataclass
class QueryResult:
    """Result of a query with citations."""
    answer: str
    citations: List[Citation]
    entities_mentioned: List[Dict[str, Any]]
    confidence: float

QUERY_UNDERSTANDING_PROMPT = """
Analyze this user query and determine:
1. What type of information they're looking for (person, event, fact, relationship)
2. Key entities or topics mentioned
3. Time constraints if any
4. The intent (lookup, summary, comparison, etc.)

Query: {query}

Return JSON:
{
  "query_type": "person|event|fact|relationship|general",
  "entities": ["name1", "name2"],
  "topics": ["topic1"],
  "time_range": {"start": null, "end": null},
  "intent": "lookup|summary|list|comparison"
}
"""

RESPONSE_GENERATION_PROMPT = """
Generate a helpful response to the user's query based on the following evidence.

Query: {query}

Evidence:
{evidence}

Guidelines:
- Answer based ONLY on the provided evidence
- Cite sources using [Source: type] format
- If information is uncertain, say so with confidence level
- If you can't answer from evidence, say "I don't have information about that"
- Be concise but complete

Response:
"""

class RetrievalOrchestrator:
    """Orchestrates retrieval and response generation."""

    def __init__(self, llm: Optional[LLMProvider] = None):
        self.llm = llm or get_llm_provider()

    async def query(self, user_id: UUID, query: str) -> QueryResult:
        """Process a user query and return evidence-backed response."""

        # Step 1: Understand the query
        query_analysis = await self._analyze_query(query)

        # Step 2: Retrieve relevant entities and evidence
        evidence = await self._retrieve_evidence(user_id, query_analysis)

        # Step 3: Generate response with citations
        result = await self._generate_response(query, evidence)

        return result

    async def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Analyze query to understand intent."""
        prompt = QUERY_UNDERSTANDING_PROMPT.format(query=query)

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are a query analysis assistant. Return only valid JSON.",
            temperature=0.1
        )

        try:
            return json.loads(response)
        except:
            return {
                "query_type": "general",
                "entities": [],
                "topics": [],
                "intent": "lookup"
            }

    async def _retrieve_evidence(
        self,
        user_id: UUID,
        query_analysis: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant evidence from database."""
        evidence = []

        async with get_session() as session:
            from sqlalchemy import select, or_

            # Search entities by name
            entity_names = query_analysis.get('entities', [])
            if entity_names:
                for name in entity_names:
                    result = await session.execute(
                        select(Entity).where(
                            Entity.user_id == user_id,
                            Entity.name.ilike(f"%{name}%")
                        ).limit(5)
                    )
                    entities = result.scalars().all()

                    for entity in entities:
                        # Get evidence links
                        evidence_result = await session.execute(
                            select(EvidenceLink).where(
                                EvidenceLink.entity_id == entity.id
                            ).limit(3)
                        )
                        links = evidence_result.scalars().all()

                        evidence.append({
                            'type': 'entity',
                            'entity_type': entity.entity_type,
                            'name': entity.name,
                            'properties': entity.properties,
                            'confidence': entity.confidence,
                            'sources': [
                                {'excerpt': l.excerpt, 'context': l.context}
                                for l in links
                            ]
                        })

            # Search events if query type is event
            if query_analysis.get('query_type') == 'event':
                result = await session.execute(
                    select(Event).where(
                        Event.user_id == user_id
                    ).order_by(Event.start_time.desc()).limit(10)
                )
                events = result.scalars().all()

                for event in events:
                    evidence.append({
                        'type': 'event',
                        'title': event.title,
                        'start_time': event.start_time.isoformat() if event.start_time else None,
                        'participants': event.participants,
                        'description': event.description,
                        'confidence': event.confidence
                    })

            # Search semantic knowledge
            topics = query_analysis.get('topics', [])
            if topics:
                for topic in topics:
                    result = await session.execute(
                        select(SemanticKnowledge).where(
                            SemanticKnowledge.user_id == user_id,
                            or_(
                                SemanticKnowledge.topic.ilike(f"%{topic}%"),
                                SemanticKnowledge.domain.ilike(f"%{topic}%")
                            )
                        ).limit(5)
                    )
                    knowledge = result.scalars().all()

                    for k in knowledge:
                        evidence.append({
                            'type': 'knowledge',
                            'domain': k.domain,
                            'topic': k.topic,
                            'fact': k.fact,
                            'confidence': k.confidence
                        })

        return evidence

    async def _generate_response(
        self,
        query: str,
        evidence: List[Dict[str, Any]]
    ) -> QueryResult:
        """Generate response with citations."""

        if not evidence:
            return QueryResult(
                answer="I don't have any information about that in my knowledge base.",
                citations=[],
                entities_mentioned=[],
                confidence=0.0
            )

        # Format evidence for prompt
        evidence_text = "\n\n".join([
            f"[{e['type'].upper()}] {json.dumps(e, indent=2, default=str)}"
            for e in evidence
        ])

        prompt = RESPONSE_GENERATION_PROMPT.format(
            query=query,
            evidence=evidence_text
        )

        response = await self.llm.generate(
            prompt=prompt,
            system_prompt="You are a helpful assistant that answers questions based on evidence. Always cite your sources.",
            temperature=0.3
        )

        # Extract citations
        citations = []
        for e in evidence:
            if e.get('sources'):
                for s in e['sources']:
                    citations.append(Citation(
                        source_type=e['type'],
                        source_id=e.get('name', e.get('title', 'unknown')),
                        excerpt=s.get('excerpt', '')[:200],
                        confidence=e.get('confidence', 0.5)
                    ))

        # Calculate overall confidence
        avg_confidence = sum(e.get('confidence', 0.5) for e in evidence) / len(evidence)

        return QueryResult(
            answer=response,
            citations=citations,
            entities_mentioned=[e for e in evidence if e['type'] == 'entity'],
            confidence=avg_confidence
        )

3. Commit: "Add Retrieval orchestrator"
```

---

### Agent 2: Chat API Endpoint

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Chat API endpoint with streaming support.

1. Read existing code:
   - backend/api/v1/ (existing endpoints)
   - backend/agents/retriever.py

2. Create backend/api/v1/chat.py:

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.api.deps import get_current_user
from backend.db.models import User, Conversation, Message
from backend.db.session import get_session
from backend.agents.retriever import RetrievalOrchestrator

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatMessage(BaseModel):
    role: str  # user, assistant
    content: str
    citations: Optional[List[dict]] = None
    timestamp: Optional[datetime] = None

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[UUID] = None

class ChatResponse(BaseModel):
    message: str
    citations: List[dict]
    entities: List[dict]
    confidence: float
    conversation_id: UUID

class ConversationResponse(BaseModel):
    id: UUID
    messages: List[ChatMessage]
    created_at: datetime
    updated_at: datetime

@router.post("/message", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    current_user: User = Depends(get_current_user)
):
    """Send a message and get an evidence-backed response."""
    orchestrator = RetrievalOrchestrator()

    # Query the knowledge base
    result = await orchestrator.query(current_user.id, request.message)

    # Save to conversation history
    async with get_session() as session:
        if request.conversation_id:
            # Get existing conversation
            conversation = await session.get(Conversation, request.conversation_id)
            if not conversation or conversation.user_id != current_user.id:
                raise HTTPException(status_code=404, detail="Conversation not found")
        else:
            # Create new conversation
            conversation = Conversation(
                user_id=current_user.id,
                created_at=datetime.utcnow()
            )
            session.add(conversation)
            await session.flush()

        # Save user message
        user_msg = Message(
            conversation_id=conversation.id,
            role='user',
            content=request.message,
            created_at=datetime.utcnow()
        )
        session.add(user_msg)

        # Save assistant response
        assistant_msg = Message(
            conversation_id=conversation.id,
            role='assistant',
            content=result.answer,
            metadata={
                'citations': [
                    {
                        'source_type': c.source_type,
                        'source_id': c.source_id,
                        'excerpt': c.excerpt,
                        'confidence': c.confidence
                    }
                    for c in result.citations
                ],
                'confidence': result.confidence
            },
            created_at=datetime.utcnow()
        )
        session.add(assistant_msg)

        await session.commit()

        return ChatResponse(
            message=result.answer,
            citations=[
                {
                    'source_type': c.source_type,
                    'source_id': c.source_id,
                    'excerpt': c.excerpt,
                    'confidence': c.confidence
                }
                for c in result.citations
            ],
            entities=result.entities_mentioned,
            confidence=result.confidence,
            conversation_id=conversation.id
        )

@router.post("/message/stream")
async def send_message_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user)
):
    """Stream a response (for real-time UI updates)."""

    async def generate():
        orchestrator = RetrievalOrchestrator()
        result = await orchestrator.query(current_user.id, request.message)

        # Stream the response in chunks
        words = result.answer.split()
        for i, word in enumerate(words):
            yield f"data: {json.dumps({'type': 'text', 'content': word + ' '})}\n\n"

        # Send citations at the end
        yield f"data: {json.dumps({'type': 'citations', 'citations': [{'source_type': c.source_type, 'source_id': c.source_id, 'excerpt': c.excerpt} for c in result.citations]})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'confidence': result.confidence})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")

@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    limit: int = 20
):
    """List user's conversations."""
    async with get_session() as session:
        from sqlalchemy import select

        result = await session.execute(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        conversations = result.scalars().all()

        responses = []
        for conv in conversations:
            msgs_result = await session.execute(
                select(Message)
                .where(Message.conversation_id == conv.id)
                .order_by(Message.created_at)
            )
            messages = msgs_result.scalars().all()

            responses.append(ConversationResponse(
                id=conv.id,
                messages=[
                    ChatMessage(
                        role=m.role,
                        content=m.content,
                        citations=m.metadata.get('citations') if m.metadata else None,
                        timestamp=m.created_at
                    )
                    for m in messages
                ],
                created_at=conv.created_at,
                updated_at=conv.updated_at
            ))

        return responses

@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user)
):
    """Get a specific conversation."""
    async with get_session() as session:
        conversation = await session.get(Conversation, conversation_id)
        if not conversation or conversation.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")

        from sqlalchemy import select
        msgs_result = await session.execute(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at)
        )
        messages = msgs_result.scalars().all()

        return ConversationResponse(
            id=conversation.id,
            messages=[
                ChatMessage(
                    role=m.role,
                    content=m.content,
                    citations=m.metadata.get('citations') if m.metadata else None,
                    timestamp=m.created_at
                )
                for m in messages
            ],
            created_at=conversation.created_at,
            updated_at=conversation.updated_at
        )

3. Register router in backend/api/v1/__init__.py

4. Commit: "Add Chat API endpoint with streaming"
```

---

### Agent 3: Prompts API Endpoint

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Prompts API for progressive capture.

1. Create backend/api/v1/prompts.py:

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from enum import Enum

from backend.api.deps import get_current_user
from backend.db.models import User
from backend.db.session import get_session
from backend.services.prompt_queue import PromptQueue

router = APIRouter(prefix="/prompts", tags=["prompts"])

class PromptType(str, Enum):
    RELATIONSHIP = "relationship"
    PREFERENCE = "preference"
    SIGNIFICANCE = "significance"
    DISAMBIGUATION = "disambiguation"
    CONFIRMATION = "confirmation"

class PromptOption(BaseModel):
    value: str
    label: str
    description: Optional[str] = None

class Prompt(BaseModel):
    id: UUID
    type: PromptType
    question: str
    context: Optional[str] = None
    entity_id: Optional[UUID] = None
    entity_name: Optional[str] = None
    options: Optional[List[PromptOption]] = None
    allow_custom: bool = True
    priority: int = 0
    created_at: datetime

class PromptResponse(BaseModel):
    prompt_id: UUID
    answer: str
    custom_input: Optional[str] = None

class PromptsListResponse(BaseModel):
    prompts: List[Prompt]
    total: int

@router.get("", response_model=PromptsListResponse)
async def get_pending_prompts(
    current_user: User = Depends(get_current_user),
    limit: int = 10
):
    """Get pending prompts for user to answer."""
    queue = PromptQueue()
    prompts = await queue.get_pending(current_user.id, limit=limit)

    return PromptsListResponse(
        prompts=prompts,
        total=len(prompts)
    )

@router.post("/{prompt_id}/respond")
async def respond_to_prompt(
    prompt_id: UUID,
    response: PromptResponse,
    current_user: User = Depends(get_current_user)
):
    """Submit response to a prompt."""
    queue = PromptQueue()

    try:
        result = await queue.process_response(
            user_id=current_user.id,
            prompt_id=prompt_id,
            answer=response.answer,
            custom_input=response.custom_input
        )
        return {"status": "success", "updated": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/{prompt_id}/skip")
async def skip_prompt(
    prompt_id: UUID,
    current_user: User = Depends(get_current_user)
):
    """Skip a prompt (will be asked again later)."""
    queue = PromptQueue()
    await queue.skip_prompt(current_user.id, prompt_id)
    return {"status": "skipped"}

@router.post("/{prompt_id}/dismiss")
async def dismiss_prompt(
    prompt_id: UUID,
    current_user: User = Depends(get_current_user)
):
    """Permanently dismiss a prompt."""
    queue = PromptQueue()
    await queue.dismiss_prompt(current_user.id, prompt_id)
    return {"status": "dismissed"}

2. Create placeholder backend/services/prompt_queue.py:

from typing import List, Optional
from uuid import UUID
from datetime import datetime

class PromptQueue:
    """Manages progressive capture prompts."""

    async def get_pending(self, user_id: UUID, limit: int = 10) -> List[dict]:
        """Get pending prompts for user."""
        # TODO: Implement in Week 9-10
        return []

    async def process_response(
        self,
        user_id: UUID,
        prompt_id: UUID,
        answer: str,
        custom_input: Optional[str] = None
    ) -> dict:
        """Process user's response to a prompt."""
        # TODO: Implement in Week 9-10
        return {}

    async def skip_prompt(self, user_id: UUID, prompt_id: UUID):
        """Skip a prompt."""
        pass

    async def dismiss_prompt(self, user_id: UUID, prompt_id: UUID):
        """Permanently dismiss a prompt."""
        pass

3. Register router in backend/api/v1/__init__.py

4. Commit: "Add Prompts API endpoint"
```

---

### Agent 4: Export API Endpoint

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Export API for data portability.

1. Create backend/api/v1/export.py:

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json

from backend.api.deps import get_current_user
from backend.db.models import User
from backend.db.session import get_session
from backend.db.models import (
    Entity, Relationship, Event, Preference, CoreValue,
    Decision, SemanticKnowledge, AutobiographicalNarrative,
    ReasoningPattern, CommunicationProfile, RawArtifact, EvidenceLink
)

router = APIRouter(prefix="/export", tags=["export"])

class ExportMetadata(BaseModel):
    exported_at: datetime
    user_id: str
    version: str = "1.0"
    schema_version: str = "cognitive-memory-v1"

class ExportSummary(BaseModel):
    entities: int
    relationships: int
    events: int
    preferences: int
    decisions: int
    knowledge_items: int
    artifacts: int

@router.get("/summary")
async def get_export_summary(
    current_user: User = Depends(get_current_user)
) -> ExportSummary:
    """Get summary of data available for export."""
    async with get_session() as session:
        from sqlalchemy import select, func

        counts = {}
        models = [
            ('entities', Entity),
            ('relationships', Relationship),
            ('events', Event),
            ('preferences', Preference),
            ('decisions', Decision),
            ('knowledge_items', SemanticKnowledge),
            ('artifacts', RawArtifact)
        ]

        for name, model in models:
            result = await session.execute(
                select(func.count()).select_from(model).where(
                    model.user_id == current_user.id
                )
            )
            counts[name] = result.scalar()

        return ExportSummary(**counts)

@router.get("/full")
async def export_full(
    current_user: User = Depends(get_current_user)
):
    """Export all user data as JSON."""

    async def generate_export():
        async with get_session() as session:
            from sqlalchemy import select

            # Start JSON
            yield '{\n'
            yield f'"metadata": {json.dumps({"exported_at": datetime.utcnow().isoformat(), "user_id": str(current_user.id), "version": "1.0"})},\n'

            # Export entities
            yield '"entities": [\n'
            result = await session.execute(
                select(Entity).where(Entity.user_id == current_user.id)
            )
            entities = result.scalars().all()
            for i, entity in enumerate(entities):
                yield json.dumps({
                    'id': str(entity.id),
                    'type': entity.entity_type,
                    'name': entity.name,
                    'properties': entity.properties,
                    'confidence': entity.confidence,
                    'created_at': entity.created_at.isoformat() if entity.created_at else None
                })
                yield ',\n' if i < len(entities) - 1 else '\n'
            yield '],\n'

            # Export relationships
            yield '"relationships": [\n'
            result = await session.execute(
                select(Relationship).where(Relationship.user_id == current_user.id)
            )
            relationships = result.scalars().all()
            for i, rel in enumerate(relationships):
                yield json.dumps({
                    'id': str(rel.id),
                    'source_entity_id': str(rel.source_entity_id),
                    'target_entity_id': str(rel.target_entity_id),
                    'type': rel.relationship_type,
                    'properties': rel.properties,
                    'confidence': rel.confidence
                })
                yield ',\n' if i < len(relationships) - 1 else '\n'
            yield '],\n'

            # Export events
            yield '"events": [\n'
            result = await session.execute(
                select(Event).where(Event.user_id == current_user.id)
            )
            events = result.scalars().all()
            for i, event in enumerate(events):
                yield json.dumps({
                    'id': str(event.id),
                    'title': event.title,
                    'event_type': event.event_type,
                    'start_time': event.start_time.isoformat() if event.start_time else None,
                    'end_time': event.end_time.isoformat() if event.end_time else None,
                    'location': event.location,
                    'participants': event.participants,
                    'description': event.description
                })
                yield ',\n' if i < len(events) - 1 else '\n'
            yield '],\n'

            # Export preferences
            yield '"preferences": [\n'
            result = await session.execute(
                select(Preference).where(Preference.user_id == current_user.id)
            )
            preferences = result.scalars().all()
            for i, pref in enumerate(preferences):
                yield json.dumps({
                    'id': str(pref.id),
                    'type': pref.preference_type,
                    'category': pref.category,
                    'subject': pref.subject,
                    'strength': pref.strength,
                    'is_verified': pref.is_verified
                })
                yield ',\n' if i < len(preferences) - 1 else '\n'
            yield '],\n'

            # Export semantic knowledge
            yield '"knowledge": [\n'
            result = await session.execute(
                select(SemanticKnowledge).where(SemanticKnowledge.user_id == current_user.id)
            )
            knowledge = result.scalars().all()
            for i, k in enumerate(knowledge):
                yield json.dumps({
                    'id': str(k.id),
                    'domain': k.domain,
                    'topic': k.topic,
                    'fact': k.fact,
                    'confidence': k.confidence
                })
                yield ',\n' if i < len(knowledge) - 1 else '\n'
            yield '],\n'

            # Export evidence links
            yield '"evidence_links": [\n'
            result = await session.execute(
                select(EvidenceLink).where(EvidenceLink.user_id == current_user.id)
            )
            links = result.scalars().all()
            for i, link in enumerate(links):
                yield json.dumps({
                    'id': str(link.id),
                    'entity_id': str(link.entity_id) if link.entity_id else None,
                    'artifact_id': str(link.artifact_id),
                    'excerpt': link.excerpt,
                    'context': link.context,
                    'confidence': link.confidence
                })
                yield ',\n' if i < len(links) - 1 else '\n'
            yield ']\n'

            yield '}\n'

    return StreamingResponse(
        generate_export(),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=continuum-export-{datetime.utcnow().strftime('%Y%m%d')}.json"
        }
    )

@router.get("/entities")
async def export_entities(
    current_user: User = Depends(get_current_user)
):
    """Export just entities."""
    async with get_session() as session:
        from sqlalchemy import select

        result = await session.execute(
            select(Entity).where(Entity.user_id == current_user.id)
        )
        entities = result.scalars().all()

        return {
            "entities": [
                {
                    'id': str(e.id),
                    'type': e.entity_type,
                    'name': e.name,
                    'properties': e.properties
                }
                for e in entities
            ]
        }

2. Register router in backend/api/v1/__init__.py

3. Commit: "Add Export API endpoint"
```

---

## Post-Completion

```bash
# Test APIs
uv run pytest tests/api/v1/test_chat.py
uv run pytest tests/api/v1/test_export.py

# Test chat endpoint manually
curl -X POST http://localhost:8000/api/v1/chat/message \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Who is Sarah Chen?"}'

# Test export
curl http://localhost:8000/api/v1/export/summary \
  -H "Authorization: Bearer $TOKEN"
```
