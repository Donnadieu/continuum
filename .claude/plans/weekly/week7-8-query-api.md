# Week 7-8: Query Interface & API

## Prerequisites
- Week 1-6 complete (schemas, storage, Neo4j, sync, extraction all working)
- Entities indexed in Neo4j, canonical files in Storage

## Infrastructure

**Query Target:** Neo4j (graph traversal + vector search)
**Full Records:** Supabase Storage (canonical JSON files)
**Session State:** Supabase Postgres

---

## Launch 4 Parallel Agents

---

### Agent 1: Retrieval Orchestrator

**Scope:** Create retrieval orchestrator that queries Neo4j and assembles evidence-backed responses

**Files:**
- `backend/query/__init__.py` (NEW)
- `backend/query/retriever.py` (NEW)

**Deliverables:**
```python
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import json

from backend.llm.provider import get_llm_provider, LLMProvider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import extract_id_from_urn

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
    """Orchestrates retrieval from Neo4j and response generation."""

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        graph: Optional[Neo4jService] = None,
        storage: Optional[StorageService] = None
    ):
        self.llm = llm or get_llm_provider()
        self.graph = graph
        self.storage = storage or get_storage_service()

    async def query(self, user_id: str, query: str) -> QueryResult:
        """Process a user query and return evidence-backed response."""

        # Step 1: Understand the query
        query_analysis = await self._analyze_query(query)

        # Step 2: Retrieve relevant entities and evidence via Neo4j
        evidence = await self._retrieve_evidence(user_id, query_analysis, query)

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
        user_id: str,
        query_analysis: Dict[str, Any],
        original_query: str
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant evidence from Neo4j graph."""
        evidence = []

        if not self.graph:
            return evidence

        # Search by entity names using Cypher
        entity_names = query_analysis.get('entities', [])
        for name in entity_names:
            # Person lookup with recent episodes
            person_result = await self.graph.query(
                """
                MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
                WHERE toLower(p.canonical_name) CONTAINS toLower($name)
                OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
                WITH p, e
                ORDER BY e.occurred_at DESC
                RETURN p, collect(e)[0..5] as episodes
                LIMIT 1
                """,
                {'user_id': user_id, 'name': name}
            )

            for record in person_result:
                person = record.get('p', {})
                episodes = record.get('episodes', [])

                # Fetch full canonical record from storage
                person_id = extract_id_from_urn(person.get('id', ''))
                full_record = await self.storage.read_memory(
                    user_id, 'person', person_id
                )

                evidence.append({
                    'type': 'person',
                    'name': person.get('canonical_name'),
                    'email': person.get('emails', [None])[0],
                    'company': person.get('current_company'),
                    'title': person.get('current_title'),
                    'confidence': person.get('confidence', 0.5),
                    'recent_episodes': [
                        {'summary': ep.get('summary'), 'date': ep.get('occurred_at')}
                        for ep in episodes if ep
                    ],
                    'evidence_refs': full_record.get('evidence', []) if full_record else []
                })

        # Relationship query
        if query_analysis.get('query_type') == 'relationship':
            for name in entity_names:
                rel_result = await self.graph.query(
                    """
                    MATCH (u:User {id: $user_id})-[r:KNOWS]->(p:Person)
                    WHERE toLower(p.canonical_name) CONTAINS toLower($name)
                    OPTIONAL MATCH (u)-[:OWNS]->(first:Episode)<-[:HOW_MET]-(r)
                    RETURN p, r, first
                    LIMIT 1
                    """,
                    {'user_id': user_id, 'name': name}
                )

                for record in rel_result:
                    evidence.append({
                        'type': 'relationship',
                        'person_name': record.get('p', {}).get('canonical_name'),
                        'relationship_type': record.get('r', {}).get('relationship_type'),
                        'trust_level': record.get('r', {}).get('trust_level'),
                        'how_met': record.get('first', {}).get('summary') if record.get('first') else None,
                        'confidence': record.get('r', {}).get('confidence', 0.5)
                    })

        # Event/episode lookup
        if query_analysis.get('query_type') == 'event':
            event_result = await self.graph.query(
                """
                MATCH (u:User {id: $user_id})-[:OWNS]->(e:Episode)
                RETURN e
                ORDER BY e.occurred_at DESC
                LIMIT 10
                """,
                {'user_id': user_id}
            )

            for record in event_result:
                ep = record.get('e', {})
                evidence.append({
                    'type': 'episode',
                    'summary': ep.get('summary'),
                    'occurred_at': ep.get('occurred_at'),
                    'location': ep.get('location'),
                    'episode_type': ep.get('episode_type'),
                    'significance': ep.get('significance_score'),
                    'confidence': 0.9
                })

        # Semantic search for topics
        topics = query_analysis.get('topics', [])
        if topics:
            for topic in topics:
                knowledge_result = await self.graph.query(
                    """
                    MATCH (u:User {id: $user_id})-[:OWNS]->(k:SemanticKnowledge)
                    WHERE toLower(k.topic) CONTAINS toLower($topic)
                       OR toLower(k.domain) CONTAINS toLower($topic)
                       OR toLower(k.fact) CONTAINS toLower($topic)
                    RETURN k
                    LIMIT 5
                    """,
                    {'user_id': user_id, 'topic': topic}
                )

                for record in knowledge_result:
                    k = record.get('k', {})
                    evidence.append({
                        'type': 'knowledge',
                        'domain': k.get('domain'),
                        'topic': k.get('topic'),
                        'fact': k.get('fact'),
                        'confidence': k.get('confidence', 0.5)
                    })

        # Vector semantic search if we have embeddings
        if not evidence and self.llm:
            query_embedding = await self.llm.embed(original_query)
            
            vector_results = await self.graph.semantic_search(
                user_id, query_embedding, 'Person', limit=5
            )
            for result in vector_results:
                person = result.get('node', {})
                evidence.append({
                    'type': 'person',
                    'name': person.get('canonical_name'),
                    'confidence': result.get('score', 0.5),
                    'match_type': 'semantic'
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
            system_prompt="You are a helpful assistant that answers questions based on the user's personal knowledge base.",
            temperature=0.3
        )

        # Build citations from evidence
        citations = []
        for e in evidence:
            if e.get('evidence_refs'):
                for ref in e['evidence_refs'][:2]:
                    citations.append(Citation(
                        source_type=ref.get('type', 'unknown'),
                        source_id=ref.get('@ref', ''),
                        excerpt='',
                        confidence=e.get('confidence', 0.5)
                    ))

        # Calculate overall confidence
        avg_confidence = sum(e.get('confidence', 0.5) for e in evidence) / len(evidence) if evidence else 0

        return QueryResult(
            answer=response,
            citations=citations,
            entities_mentioned=[e for e in evidence if e['type'] in ('person', 'episode')],
            confidence=avg_confidence
        )

    async def who_is(self, user_id: str, person_name: str) -> QueryResult:
        """Specialized query for 'Who is X?' questions."""
        
        if not self.graph:
            return QueryResult(answer="Graph service not available", citations=[], entities_mentioned=[], confidence=0)

        result = await self.graph.query(
            """
            MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
            WHERE toLower(p.canonical_name) CONTAINS toLower($name)
            
            OPTIONAL MATCH (u)-[r:KNOWS]->(p)
            OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
            
            WITH p, r, e
            ORDER BY e.occurred_at DESC
            
            RETURN p, r, collect(e)[0..5] as recent_episodes
            LIMIT 1
            """,
            {'user_id': user_id, 'name': person_name}
        )

        if not result:
            return QueryResult(
                answer=f"I don't have any information about {person_name}.",
                citations=[],
                entities_mentioned=[],
                confidence=0
            )

        record = result[0]
        person = record.get('p', {})
        relationship = record.get('r', {})
        episodes = record.get('recent_episodes', [])

        # Build response
        parts = []
        parts.append(f"{person.get('canonical_name')} is")
        
        if relationship:
            parts.append(f"your {relationship.get('relationship_type', 'contact')}")
        
        if person.get('current_title') and person.get('current_company'):
            parts.append(f", a {person.get('current_title')} at {person.get('current_company')}")
        elif person.get('current_company'):
            parts.append(f" at {person.get('current_company')}")
        
        parts.append(".")

        if episodes:
            parts.append(f" You last interacted when: {episodes[0].get('summary', 'unknown event')}")

        answer = " ".join(parts)

        return QueryResult(
            answer=answer,
            citations=[],
            entities_mentioned=[person],
            confidence=person.get('confidence', 0.7)
        )
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create retrieval orchestrator for evidence-backed query responses using Neo4j.

1. Read existing code:
   - backend/llm/provider.py (LLM interface)
   - backend/graph/service.py (Neo4j service)
   - backend/storage/interface.py (storage service)

2. Create backend/query/__init__.py

3. Create backend/query/retriever.py with:
   - Citation and QueryResult dataclasses
   - RetrievalOrchestrator class
   - query() - main query method
   - _analyze_query() - LLM query understanding
   - _retrieve_evidence() - Neo4j Cypher queries for entities, relationships, episodes, knowledge
   - _generate_response() - LLM response with citations
   - who_is() - specialized person lookup
   - Vector semantic search fallback

4. Add tests in tests/query/test_retriever.py

5. Commit: "Add retrieval orchestrator with Neo4j queries"
```

---

### Agent 2: Chat API Endpoint

**Scope:** Create chat API with streaming responses

**Files:**
- `backend/api/v1/chat.py` (NEW)

**Deliverables:**
```python
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import json

from supabase import create_client, Client
from backend.config import settings
from backend.auth.dependencies import get_current_user
from backend.query.retriever import RetrievalOrchestrator, QueryResult
from backend.graph.service import Neo4jService
from backend.storage.interface import get_storage_service
from backend.llm.provider import get_llm_provider

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    citations: List[Dict[str, Any]]
    entities: List[Dict[str, Any]]
    confidence: float
    session_id: str

# Initialize services
supabase: Client = create_client(settings.supabase_url, settings.supabase_service_key)

def get_neo4j_service():
    return Neo4jService(
        settings.neo4j_uri,
        settings.neo4j_username,
        settings.neo4j_password
    )

@router.post("/message", response_model=ChatResponse)
async def send_message(
    chat: ChatMessage,
    current_user = Depends(get_current_user)
):
    """Send a message and get a response with citations."""
    user_id = str(current_user.id)
    
    # Get or create session
    session_id = chat.session_id
    if not session_id:
        # Create new session in Postgres
        result = supabase.table('sessions').insert({
            'user_id': user_id,
            'started_at': datetime.utcnow().isoformat(),
            'last_activity_at': datetime.utcnow().isoformat(),
            'turn_count': 0
        }).execute()
        session_id = result.data[0]['id']
    
    # Store user message in conversation turns
    supabase.table('conversation_turns').insert({
        'session_id': session_id,
        'role': 'user',
        'content': chat.message,
        'created_at': datetime.utcnow().isoformat()
    }).execute()

    # Query the memory system
    graph = get_neo4j_service()
    storage = get_storage_service()
    llm = get_llm_provider()
    
    orchestrator = RetrievalOrchestrator(llm=llm, graph=graph, storage=storage)
    
    # Detect query type and route
    message_lower = chat.message.lower()
    if message_lower.startswith("who is"):
        person_name = chat.message[7:].strip().rstrip("?")
        result = await orchestrator.who_is(user_id, person_name)
    elif message_lower.startswith("how do i know"):
        person_name = chat.message[14:].strip().rstrip("?")
        result = await orchestrator.query(user_id, f"relationship with {person_name}")
    else:
        result = await orchestrator.query(user_id, chat.message)

    # Store assistant response
    supabase.table('conversation_turns').insert({
        'session_id': session_id,
        'role': 'assistant',
        'content': result.answer,
        'created_at': datetime.utcnow().isoformat()
    }).execute()

    # Update session
    supabase.table('sessions').update({
        'last_activity_at': datetime.utcnow().isoformat(),
        'turn_count': supabase.table('sessions').select('turn_count').eq('id', session_id).execute().data[0]['turn_count'] + 1
    }).eq('id', session_id).execute()

    await graph.close()

    return ChatResponse(
        response=result.answer,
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
        session_id=session_id
    )

@router.post("/message/stream")
async def stream_message(
    chat: ChatMessage,
    current_user = Depends(get_current_user)
):
    """Stream a response token by token."""
    user_id = str(current_user.id)

    async def generate():
        graph = get_neo4j_service()
        storage = get_storage_service()
        llm = get_llm_provider()
        
        orchestrator = RetrievalOrchestrator(llm=llm, graph=graph, storage=storage)
        
        # Get evidence first
        query_analysis = await orchestrator._analyze_query(chat.message)
        evidence = await orchestrator._retrieve_evidence(user_id, query_analysis, chat.message)
        
        if not evidence:
            yield json.dumps({'token': "I don't have information about that.", 'done': True})
            return

        # Format evidence
        evidence_text = "\n\n".join([
            f"[{e['type'].upper()}] {json.dumps(e, default=str)}"
            for e in evidence
        ])

        prompt = f"""Generate a helpful response based on this evidence:

{evidence_text}

Query: {chat.message}

Response:"""

        # Stream response
        async for token in llm.generate_stream(
            prompt=prompt,
            system_prompt="You are a helpful assistant answering from the user's personal knowledge base.",
            temperature=0.3
        ):
            yield json.dumps({'token': token, 'done': False}) + '\n'

        # Final message with metadata
        yield json.dumps({
            'token': '',
            'done': True,
            'entities': [e for e in evidence if e['type'] == 'person'],
            'confidence': sum(e.get('confidence', 0.5) for e in evidence) / len(evidence) if evidence else 0
        }) + '\n'

        await graph.close()

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson"
    )

@router.get("/history/{session_id}")
async def get_chat_history(
    session_id: str,
    current_user = Depends(get_current_user)
):
    """Get conversation history for a session."""
    # Verify session belongs to user
    session = supabase.table('sessions').select('*').eq('id', session_id).eq('user_id', str(current_user.id)).execute()
    
    if not session.data:
        raise HTTPException(status_code=404, detail="Session not found")

    # Get turns
    turns = supabase.table('conversation_turns').select('*').eq('session_id', session_id).order('created_at').execute()

    return {
        'session': session.data[0],
        'messages': [
            {
                'role': t['role'],
                'content': t['content'],
                'timestamp': t['created_at']
            }
            for t in turns.data
        ]
    }

@router.get("/sessions")
async def list_sessions(
    current_user = Depends(get_current_user),
    limit: int = 20
):
    """List user's chat sessions."""
    sessions = supabase.table('sessions').select('*').eq('user_id', str(current_user.id)).order('last_activity_at', desc=True).limit(limit).execute()

    return {'sessions': sessions.data}
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Chat API endpoint with Neo4j retrieval and streaming.

1. Read existing code:
   - backend/query/retriever.py (orchestrator)
   - backend/graph/service.py
   - backend/auth/dependencies.py

2. Create backend/api/v1/chat.py with:
   - POST /chat/message - send message, get response
   - POST /chat/message/stream - streaming response
   - GET /chat/history/{session_id} - conversation history
   - GET /chat/sessions - list sessions
   - Session management in Supabase Postgres
   - Special handling for "Who is X?" and "How do I know X?"

3. Add tests in tests/api/v1/test_chat.py

4. Commit: "Add Chat API with Neo4j retrieval"
```

---

### Agent 3: Memory Dashboard API

**Scope:** API endpoints for memory dashboard UI

**Files:**
- `backend/api/v1/memory.py` (NEW)

**Deliverables:**
```python
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

from backend.auth.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.storage.interface import get_storage_service
from backend.config import settings

router = APIRouter(prefix="/memory", tags=["memory"])

class MemoryStats(BaseModel):
    people_count: int
    episode_count: int
    relationship_count: int
    knowledge_count: int
    preference_count: int
    last_sync: Optional[str]

class PersonSummary(BaseModel):
    id: str
    name: str
    email: Optional[str]
    company: Optional[str]
    title: Optional[str]
    relationship_type: Optional[str]
    last_interaction: Optional[str]
    confidence: float

class EpisodeSummary(BaseModel):
    id: str
    summary: str
    occurred_at: str
    episode_type: str
    participant_count: int
    significance: float

def get_neo4j():
    return Neo4jService(
        settings.neo4j_uri,
        settings.neo4j_username,
        settings.neo4j_password
    )

@router.get("/stats", response_model=MemoryStats)
async def get_memory_stats(current_user = Depends(get_current_user)):
    """Get memory statistics for dashboard."""
    user_id = str(current_user.id)
    graph = get_neo4j()

    try:
        result = await graph.query(
            """
            MATCH (u:User {id: $user_id})
            OPTIONAL MATCH (u)-[:OWNS]->(p:Person)
            OPTIONAL MATCH (u)-[:OWNS]->(e:Episode)
            OPTIONAL MATCH (u)-[r:KNOWS]->(:Person)
            OPTIONAL MATCH (u)-[:OWNS]->(k:SemanticKnowledge)
            OPTIONAL MATCH (u)-[:OWNS]->(pref:Preference)
            RETURN 
                count(DISTINCT p) as people,
                count(DISTINCT e) as episodes,
                count(DISTINCT r) as relationships,
                count(DISTINCT k) as knowledge,
                count(DISTINCT pref) as preferences
            """,
            {'user_id': user_id}
        )

        if result:
            data = result[0]
            return MemoryStats(
                people_count=data.get('people', 0),
                episode_count=data.get('episodes', 0),
                relationship_count=data.get('relationships', 0),
                knowledge_count=data.get('knowledge', 0),
                preference_count=data.get('preferences', 0),
                last_sync=None  # TODO: Get from data_sources table
            )
        
        return MemoryStats(
            people_count=0, episode_count=0, relationship_count=0,
            knowledge_count=0, preference_count=0, last_sync=None
        )
    finally:
        await graph.close()

@router.get("/people", response_model=List[PersonSummary])
async def list_people(
    current_user = Depends(get_current_user),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
    search: Optional[str] = None
):
    """List people in memory."""
    user_id = str(current_user.id)
    graph = get_neo4j()

    try:
        if search:
            query = """
                MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
                WHERE toLower(p.canonical_name) CONTAINS toLower($search)
                   OR ANY(email IN p.emails WHERE toLower(email) CONTAINS toLower($search))
                OPTIONAL MATCH (u)-[r:KNOWS]->(p)
                OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
                WITH p, r, e
                ORDER BY e.occurred_at DESC
                RETURN p, r, collect(e)[0] as last_episode
                SKIP $offset LIMIT $limit
            """
            params = {'user_id': user_id, 'search': search, 'offset': offset, 'limit': limit}
        else:
            query = """
                MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
                OPTIONAL MATCH (u)-[r:KNOWS]->(p)
                OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
                WITH p, r, e
                ORDER BY e.occurred_at DESC
                RETURN p, r, collect(e)[0] as last_episode
                ORDER BY p.canonical_name
                SKIP $offset LIMIT $limit
            """
            params = {'user_id': user_id, 'offset': offset, 'limit': limit}

        result = await graph.query(query, params)

        return [
            PersonSummary(
                id=record.get('p', {}).get('id', ''),
                name=record.get('p', {}).get('canonical_name', 'Unknown'),
                email=record.get('p', {}).get('emails', [None])[0] if record.get('p', {}).get('emails') else None,
                company=record.get('p', {}).get('current_company'),
                title=record.get('p', {}).get('current_title'),
                relationship_type=record.get('r', {}).get('relationship_type') if record.get('r') else None,
                last_interaction=record.get('last_episode', {}).get('occurred_at') if record.get('last_episode') else None,
                confidence=record.get('p', {}).get('confidence', 0.5)
            )
            for record in result
        ]
    finally:
        await graph.close()

@router.get("/people/{person_id}")
async def get_person(
    person_id: str,
    current_user = Depends(get_current_user)
):
    """Get full person details."""
    user_id = str(current_user.id)
    storage = get_storage_service()
    graph = get_neo4j()

    try:
        # Get from storage (full canonical record)
        full_record = await storage.read_memory(user_id, 'person', person_id)

        # Get graph context
        graph_result = await graph.query(
            """
            MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person {id: $person_id})
            OPTIONAL MATCH (u)-[r:KNOWS]->(p)
            OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
            WITH p, r, e
            ORDER BY e.occurred_at DESC
            RETURN p, r, collect(e)[0..10] as episodes
            """,
            {'user_id': user_id, 'person_id': f"urn:continuum:person:{person_id}"}
        )

        relationship = None
        episodes = []
        if graph_result:
            relationship = graph_result[0].get('r')
            episodes = graph_result[0].get('episodes', [])

        return {
            'person': full_record,
            'relationship': relationship,
            'recent_episodes': [
                {'summary': e.get('summary'), 'occurred_at': e.get('occurred_at'), 'type': e.get('episode_type')}
                for e in episodes if e
            ]
        }
    finally:
        await graph.close()

@router.get("/episodes", response_model=List[EpisodeSummary])
async def list_episodes(
    current_user = Depends(get_current_user),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
    episode_type: Optional[str] = None
):
    """List episodes/events."""
    user_id = str(current_user.id)
    graph = get_neo4j()

    try:
        if episode_type:
            query = """
                MATCH (u:User {id: $user_id})-[:OWNS]->(e:Episode {episode_type: $type})
                OPTIONAL MATCH (p:Person)-[:PARTICIPATED_IN]->(e)
                RETURN e, count(p) as participant_count
                ORDER BY e.occurred_at DESC
                SKIP $offset LIMIT $limit
            """
            params = {'user_id': user_id, 'type': episode_type, 'offset': offset, 'limit': limit}
        else:
            query = """
                MATCH (u:User {id: $user_id})-[:OWNS]->(e:Episode)
                OPTIONAL MATCH (p:Person)-[:PARTICIPATED_IN]->(e)
                RETURN e, count(p) as participant_count
                ORDER BY e.occurred_at DESC
                SKIP $offset LIMIT $limit
            """
            params = {'user_id': user_id, 'offset': offset, 'limit': limit}

        result = await graph.query(query, params)

        return [
            EpisodeSummary(
                id=record.get('e', {}).get('id', ''),
                summary=record.get('e', {}).get('summary', ''),
                occurred_at=record.get('e', {}).get('occurred_at', ''),
                episode_type=record.get('e', {}).get('episode_type', 'unknown'),
                participant_count=record.get('participant_count', 0),
                significance=record.get('e', {}).get('significance_score', 0.5)
            )
            for record in result
        ]
    finally:
        await graph.close()

@router.put("/people/{person_id}/verify")
async def verify_person(
    person_id: str,
    updates: Dict[str, Any],
    current_user = Depends(get_current_user)
):
    """Verify or correct person information."""
    user_id = str(current_user.id)
    storage = get_storage_service()
    graph = get_neo4j()

    try:
        # Get current record
        record = await storage.read_memory(user_id, 'person', person_id)
        if not record:
            return {'error': 'Person not found'}

        # Apply updates
        for key, value in updates.items():
            if key in record:
                record[key] = value

        record['is_verified'] = True
        record['updated_at'] = datetime.utcnow().isoformat()
        record['version'] = record.get('version', 1) + 1

        # Write back to storage
        await storage.write_memory(user_id, 'person', person_id, record)

        # Update graph
        await graph.query(
            """
            MATCH (p:Person {id: $person_id})
            SET p += $properties
            """,
            {
                'person_id': f"urn:continuum:person:{person_id}",
                'properties': {
                    'canonical_name': record.get('canonical_name'),
                    'is_verified': True,
                    'updated_at': record['updated_at']
                }
            }
        )

        return {'status': 'verified', 'person': record}
    finally:
        await graph.close()
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Memory Dashboard API endpoints.

1. Read existing code:
   - backend/graph/service.py
   - backend/storage/interface.py
   - backend/auth/dependencies.py

2. Create backend/api/v1/memory.py with:
   - GET /memory/stats - dashboard statistics
   - GET /memory/people - list people with pagination/search
   - GET /memory/people/{id} - full person details
   - GET /memory/episodes - list episodes
   - PUT /memory/people/{id}/verify - verify/correct person
   - All queries via Neo4j Cypher
   - Full records from Storage

3. Add tests in tests/api/v1/test_memory.py

4. Commit: "Add Memory Dashboard API"
```

---

### Agent 4: Export API

**Scope:** Export user data from canonical storage

**Files:**
- `backend/api/v1/export.py` (NEW)

**Deliverables:**
```python
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Dict, Any
from datetime import datetime
import json

from backend.auth.dependencies import get_current_user
from backend.storage.interface import get_storage_service

router = APIRouter(prefix="/export", tags=["export"])

class ExportSummary(BaseModel):
    people: int
    episodes: int
    relationships: int
    preferences: int
    decisions: int
    knowledge: int
    evidence: int
    claims: int

@router.get("/summary", response_model=ExportSummary)
async def get_export_summary(current_user = Depends(get_current_user)):
    """Get summary of data available for export."""
    user_id = str(current_user.id)
    storage = get_storage_service()

    counts = {}
    memory_types = [
        'person', 'episode', 'relationship', 'preference',
        'decision', 'semantic-knowledge', 'evidence', 'claim'
    ]

    for mem_type in memory_types:
        try:
            paths = await storage.list_memories(user_id, mem_type)
            key = mem_type.replace('-', '_').replace('semantic_knowledge', 'knowledge')
            counts[key] = len(paths)
        except:
            counts[mem_type.replace('-', '_')] = 0

    return ExportSummary(
        people=counts.get('person', 0),
        episodes=counts.get('episode', 0),
        relationships=counts.get('relationship', 0),
        preferences=counts.get('preference', 0),
        decisions=counts.get('decision', 0),
        knowledge=counts.get('knowledge', 0),
        evidence=counts.get('evidence', 0),
        claims=counts.get('claim', 0)
    )

@router.get("/full")
async def export_full(current_user = Depends(get_current_user)):
    """Export all user data as streaming JSON."""
    user_id = str(current_user.id)
    storage = get_storage_service()

    async def generate_export():
        # Start JSON object
        yield '{\n'
        yield f'"metadata": {json.dumps({"exported_at": datetime.utcnow().isoformat(), "user_id": user_id, "version": "1.0", "format": "canonical-json-ld"})},\n'

        memory_types = [
            ('people', 'person'),
            ('episodes', 'episode'),
            ('relationships', 'relationship'),
            ('preferences', 'preference'),
            ('decisions', 'decision'),
            ('knowledge', 'semantic-knowledge'),
            ('evidence', 'evidence'),
            ('claims', 'claim')
        ]

        for i, (key, mem_type) in enumerate(memory_types):
            yield f'"{key}": [\n'
            
            try:
                paths = await storage.list_memories(user_id, mem_type)
                
                for j, path in enumerate(paths):
                    record = await storage.read_raw_file(user_id, path)
                    if record:
                        yield json.dumps(record, default=str)
                        yield ',\n' if j < len(paths) - 1 else '\n'
            except:
                pass
            
            yield ']'
            yield ',\n' if i < len(memory_types) - 1 else '\n'

        yield '}\n'

    return StreamingResponse(
        generate_export(),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=continuum-export-{datetime.utcnow().strftime('%Y%m%d')}.json"
        }
    )

@router.get("/memories/{memory_type}")
async def export_memory_type(
    memory_type: str,
    current_user = Depends(get_current_user)
):
    """Export specific memory type."""
    user_id = str(current_user.id)
    storage = get_storage_service()

    valid_types = ['person', 'episode', 'relationship', 'preference', 'decision', 'semantic-knowledge']
    if memory_type not in valid_types:
        return {'error': f'Invalid type. Valid types: {valid_types}'}

    paths = await storage.list_memories(user_id, memory_type)
    records = []

    for path in paths:
        record = await storage.read_raw_file(user_id, path)
        if record:
            records.append(record)

    return {
        'type': memory_type,
        'count': len(records),
        'records': records
    }

@router.get("/raw")
async def export_raw_data(current_user = Depends(get_current_user)):
    """Export raw synced data."""
    user_id = str(current_user.id)
    storage = get_storage_service()

    async def generate_raw_export():
        yield '{\n'
        yield f'"metadata": {json.dumps({"exported_at": datetime.utcnow().isoformat(), "type": "raw-data"})},\n'

        raw_types = ['email', 'calendar', 'contact']
        
        for i, raw_type in enumerate(raw_types):
            yield f'"{raw_type}": [\n'
            
            try:
                paths = await storage.list_memories(user_id, f'raw/{raw_type}')
                
                for j, path in enumerate(paths):
                    record = await storage.read_raw_file(user_id, path)
                    if record:
                        yield json.dumps(record, default=str)
                        yield ',\n' if j < len(paths) - 1 else '\n'
            except:
                pass
            
            yield ']'
            yield ',\n' if i < len(raw_types) - 1 else '\n'

        yield '}\n'

    return StreamingResponse(
        generate_raw_export(),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=continuum-raw-export-{datetime.utcnow().strftime('%Y%m%d')}.json"
        }
    )
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Export API that streams data from canonical storage.

1. Read existing code:
   - backend/storage/interface.py
   - backend/auth/dependencies.py

2. Create backend/api/v1/export.py with:
   - GET /export/summary - count of records by type
   - GET /export/full - stream all canonical JSON files
   - GET /export/memories/{type} - export specific memory type
   - GET /export/raw - export raw synced data
   - Streaming JSON responses
   - Exports actual canonical files (not database dump)

3. Register router in backend/api/v1/__init__.py

4. Add tests in tests/api/v1/test_export.py

5. Commit: "Add Export API with canonical storage streaming"
```

---

## Post-Completion

After all 4 agents complete:

```bash
cd ../epic-cognitive-memory

# Verify API files
ls backend/api/v1/
# Should see: chat.py, memory.py, export.py

ls backend/query/
# Should see: __init__.py, retriever.py

# Test APIs
uv run pytest tests/api/v1/
uv run pytest tests/query/

# Test chat endpoint manually
curl -X POST http://localhost:8000/api/v1/chat/message \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Who is Sarah Chen?"}'

# Test export
curl http://localhost:8000/api/v1/export/summary \
  -H "Authorization: Bearer $TOKEN"

# Merge and continue to Week 9-10
```
