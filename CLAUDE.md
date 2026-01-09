# Continuum

AI-powered personal context platform - An AI that actually knows you.

## Tech Stack

### Backend (Python)

- **Framework**: FastAPI with async/await
- **Database**: Supabase PostgreSQL + pgvector
- **ORM**: SQLAlchemy 2.0 (async)
- **Auth**: Supabase JWT verification
- **AI**: OpenAI embeddings and chat completions
- **Testing**: pytest + pytest-asyncio

### Frontend (React)

- **Framework**: React 18 + Vite
- **Styling**: Tailwind CSS + shadcn/ui
- **Auth**: Supabase JS client (@supabase/supabase-js)
- **State**: @tanstack/react-query

## Project Structure

```
continuum/
├── backend/                 # Python FastAPI
│   ├── api/v1/             # API routes
│   │   └── schemas/        # Pydantic request/response models
│   ├── core/               # Business logic (provenance, confidence)
│   ├── db/
│   │   ├── models/         # SQLAlchemy models
│   │   └── repositories/   # Data access layer
│   ├── agents/             # AI agents for ingestion, retrieval
│   ├── integrations/       # External APIs (Google, etc.)
│   ├── memory/             # Cognitive memory layer
│   │   └── schemas/        # JSON-LD canonical record schemas
│   ├── graph/              # Neo4j knowledge graph integration
│   ├── storage/            # Storage abstraction (Supabase/S3)
│   ├── services/           # Business logic services
│   ├── middleware/         # Security headers, rate limiting
│   └── workers/            # Background task workers
├── frontend/               # React + Vite app
│   └── src/
│       ├── components/     # UI components (shadcn/ui)
│       ├── hooks/          # React hooks (useAuth, useQuery)
│       ├── lib/            # Utilities (supabase client)
│       └── pages/          # Page components
├── supabase/migrations/    # SQL migrations for Supabase
└── tests/                  # Python tests
```

## Development Commands

### Backend

```bash
# Start development server
uv run uvicorn backend.main:app --reload --port 8000

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=backend

# Type checking
uv run mypy backend

# Linting
uv run ruff check backend
```

### Frontend

```bash
cd frontend

# Start development server
npm run dev

# Run tests
npm test

# Build for production
npm run build
```

## API Endpoints

### Authentication
```
GET    /api/v1/auth/me          # Get current authenticated user
POST   /api/v1/auth/logout      # Logout current user
```

### Integrations
```
GET    /api/v1/integrations                    # List all data sources
GET    /api/v1/integrations/google/auth-url    # Get Google OAuth URL
GET    /api/v1/integrations/google/callback    # Google OAuth callback
POST   /api/v1/integrations/linkedin/import    # Import LinkedIn profile
POST   /api/v1/integrations/manual-notes       # Add manual notes
POST   /api/v1/integrations/{source_id}/sync   # Trigger sync for source
GET    /api/v1/integrations/{source_id}/status # Get sync status
DELETE /api/v1/integrations/{source_id}        # Delete data source
```

### Entities
```
GET    /api/v1/entities                           # List entities
GET    /api/v1/entities/{entity_id}               # Get entity details
GET    /api/v1/entities/{entity_id}/evidence      # Get entity evidence
GET    /api/v1/entities/{entity_id}/relationships # Get entity relationships
POST   /api/v1/entities/{entity_id}/merges        # Merge duplicate entities
PATCH  /api/v1/entities/{entity_id}               # Update entity
```

### Evidence
```
GET    /api/v1/evidence/{evidence_id}           # Get evidence by ID
GET    /api/v1/evidence/artifact/{artifact_id}  # Get evidence for artifact
POST   /api/v1/evidence/verifications           # Verify evidence claim
```

### Chat
```
POST   /api/v1/chat                              # Send chat message with RAG
GET    /api/v1/chat/conversations                # List conversations
GET    /api/v1/chat/conversations/{id}           # Get conversation
DELETE /api/v1/chat/conversations/{id}           # Delete conversation
```

### Onboarding
```
GET    /api/v1/onboarding/status       # Get onboarding status
POST   /api/v1/onboarding/completions  # Mark onboarding complete
```

### Sync
```
POST   /api/v1/sync         # Trigger manual sync (request body required)
GET    /api/v1/sync/status  # Get sync status
```

### Prompts (Progressive Capture)
```
GET    /api/v1/prompts                      # List pending prompts
POST   /api/v1/prompts                      # Create manual prompt
GET    /api/v1/prompts/stats                # Get prompt statistics
POST   /api/v1/prompts/generate             # Generate prompts for low-confidence entities
GET    /api/v1/prompts/{id}                 # Get specific prompt
POST   /api/v1/prompts/{id}/respond         # Submit answer to prompt
POST   /api/v1/prompts/{id}/skip            # Skip prompt for later
POST   /api/v1/prompts/{id}/dismiss         # Permanently dismiss prompt
```

## Key Patterns

### 1. Provenance-First Design

Every fact must have evidence:

```python
class Evidence(Base):
    fact_id: UUID          # What fact this proves
    source_id: UUID        # Where it came from
    excerpt: str           # Exact quote from source
    confidence: float      # 0-1 confidence score
```

### 2. RAG with Citations

Responses cite source documents:

```python
async def chat(message: str, user_id: UUID):
    # Vector search for relevant facts
    context = await search_embeddings(message, user_id)
    # Generate response with citations
    response = await llm.chat(system=PROVENANCE_PROMPT, context=context)
    return ChatResponse(message=response, citations=context.sources)
```

### 3. User Isolation (RLS)

All data scoped by user_id via Row Level Security:

```sql
CREATE POLICY "Users can only see their own data"
ON entities FOR ALL
USING (user_id = auth.uid());
```

### 4. Async Everything

All I/O operations use async/await:

```python
async def get_entities(user_id: UUID) -> list[Entity]:
    async with get_session() as session:
        result = await session.execute(
            select(Entity).where(Entity.user_id == user_id)
        )
        return result.scalars().all()
```

## Environment Variables

### Backend (.env)

```
DATABASE_URL=postgresql+asyncpg://...
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=...
OPENAI_API_KEY=sk-...
```

### Frontend (frontend/.env)

```
VITE_SUPABASE_URL=https://xxx.supabase.co
VITE_SUPABASE_ANON_KEY=...
```

## Database Models

Core models in `backend/db/models/`:

- `User` - User accounts (synced with Supabase Auth)
- `Entity` - People, places, projects, concepts
- `Relationship` - Connections between entities
- `Evidence` - Proof linking facts to sources
- `DataSource` - Gmail, Calendar, Notes origins
- `RawArtifact` - Original source documents
- `Embedding` - Vector embeddings for search
- `Conversation` - Chat history

## Architecture Modules

### Memory Schemas (`backend/memory/schemas/`)

Cognitive memory layer implementing JSON-LD canonical records per Technical Spec v3:

- **Base Structures** (`base.py`)
  - `CanonicalRecord` - Base class for all memory records with JSON-LD structure
  - `RefLink` - Reference links between records (@id pattern)
  - `EvidenceRefLink` - Typed evidence references
  - URN identifier system: `urn:continuum:{type}:{user_id}:{record_id}`
  - Storage path generation for S3/Supabase

- **Record Types**
  - `ClaimRecord` - Factual claims with confidence scores and verification status
  - `EvidenceRecord` - Source evidence backing claims
  - `PreferenceRecord` / `CoreValueRecord` - User preferences and core values
  - `SemanticKnowledgeRecord` / `KnowledgeDomainRecord` - Semantic knowledge and domains
  - `AutobiographicalNarrativeRecord` / `NarrativeChapterRecord` - Generated narratives
  - `ReasoningPatternRecord` / `CommunicationProfileRecord` - Reasoning and communication patterns
  - `DecisionRecord` / `DecisionPatternRecord` - Decision history and patterns

All records follow JSON-LD structure with @context, @type, @id fields and support user isolation via RLS.

### Graph Service (`backend/graph/`)

Neo4j integration for knowledge graph capabilities:

- **Neo4jService** (`service.py`)
  - Async Neo4j driver connection management
  - Node and vector index setup
  - Index canonical records as graph nodes
  - Create typed relationships between entities
  - Cypher query execution
  - Vector similarity search using embeddings
  - Rebuild graph from canonical storage
  - Entity path finding and relationship traversal

- **Query Helpers** (`queries.py`)
  - Common graph query patterns
  - Entity-episode relationships
  - Shortest path algorithms
  - Subgraph extraction

Enables semantic search and relationship discovery beyond vector similarity.

### Storage Abstraction (`backend/storage/`)

Provider-agnostic storage for canonical JSON files:

- **StorageService Interface** (`interface.py`)
  - `write_memory()` - Write canonical records
  - `read_memory()` - Read with Pydantic deserialization
  - `list_memories()` - List records by type
  - `delete_memory()` - Delete records
  - `write_raw_data()` - Store raw sync data (Gmail, Calendar)
  - `write_event_log()` - Append-only event logging
  - `export_user_data()` - GDPR data export

- **Implementations**
  - `SupabaseStorageService` - Supabase Storage backend
  - `S3StorageService` - AWS S3 backend

Path patterns:
- Memories: `users/{user_id}/memories/{type}/{id}.json`
- Raw data: `users/{user_id}/raw/{type}/{id}.json`
- Events: `users/{user_id}/events/{type}/{timestamp}.json`

Factory function `get_storage_service()` returns configured provider.

## Testing

### Backend Tests

```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/test_api.py

# Run with verbose output
uv run pytest -v

# Run with coverage report
uv run pytest --cov=backend --cov-report=html
```

### Test Patterns

- Use `pytest-asyncio` for async tests
- Use fixtures for database setup/teardown
- Mock external APIs (OpenAI, Google)
