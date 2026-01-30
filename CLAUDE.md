# Continuum

AI-powered personal context platform - An AI that actually knows you.

## Tech Stack

### Backend (Python)

- **Framework**: FastAPI with async/await
- **Database**: Supabase PostgreSQL (sessions, sync metadata) + Supabase Storage (canonical memory data)
- **ORM**: SQLAlchemy 2.0 (async) for PostgreSQL tables
- **Knowledge Graph**: Neo4j (optional, for semantic search and relationship queries)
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
POST   /api/v1/chat/stream                       # Stream response token by token (NDJSON)
GET    /api/v1/chat/conversations                # List conversations
GET    /api/v1/chat/conversations/{id}           # Get conversation
DELETE /api/v1/chat/conversations/{id}           # Delete conversation
```

### Onboarding
```
GET    /api/v1/onboarding/status       # Get onboarding status
POST   /api/v1/onboarding/completions  # Mark onboarding complete
GET    /api/v1/onboarding/chat/start   # Start onboarding chat, get greeting
POST   /api/v1/onboarding/chat         # Send message in onboarding chat
```

### Sync
```
POST   /api/v1/sync           # Trigger manual sync (request body: {scope: "all"} or {source_types: [...]})
GET    /api/v1/sync/status    # Get sync status for all sources
GET    /api/v1/sync/progress  # Get sync progress for onboarding UI polling
```

### Prompts (Progressive Capture)
```
GET    /api/v1/prompts                      # List pending prompts
POST   /api/v1/prompts                      # Create manual prompt
GET    /api/v1/prompts/stats                # Get prompt statistics
POST   /api/v1/prompts/batch                # Batch create prompts for low-confidence entities
GET    /api/v1/prompts/{id}                 # Get specific prompt
POST   /api/v1/prompts/{id}/respond         # Submit answer to prompt
POST   /api/v1/prompts/{id}/skip            # Skip prompt for later
POST   /api/v1/prompts/{id}/dismiss         # Permanently dismiss prompt
```

### Memory Dashboard
```
GET    /api/v1/memory/stats                 # Get dashboard statistics (counts)
GET    /api/v1/memory/people                # List people with search/pagination
GET    /api/v1/memory/people/{id}           # Get person details with episodes
PUT    /api/v1/memory/people/{id}/verify    # Verify and correct person info
GET    /api/v1/memory/episodes              # List episodes with type filter
```

### Facts
```
GET    /api/v1/facts                        # List facts (stub, returns empty)
DELETE /api/v1/facts/{id}                   # Delete fact by ID (stub)
```

### Export
```
GET    /api/v1/export/summary               # Get counts of exportable records
GET    /api/v1/export/full                  # Stream full canonical data export (JSON)
GET    /api/v1/export/memories/{type}       # Export records by memory type
GET    /api/v1/export/raw                   # Stream raw synced data export (JSON)
```

## Key Patterns

### 1. Provenance-First Design

Every fact must have evidence. Evidence records are stored as JSON in Supabase Storage:

```python
# EvidenceRecord schema (backend/memory/schemas/evidence.py)
class EvidenceRecord(CanonicalRecord):
    source_type: str           # Type of source (email, calendar, etc.)
    source_integration: str    # Integration that provided the data
    source_id: str             # Original source identifier
    extracted_text: str        # Exact quote from source
    confidence: float          # 0-1 confidence score
    occurred_at: datetime      # When the event occurred
```

### 2. RAG with Citations

Responses cite source documents using MemoryService for retrieval:

```python
async def chat(message: str, user_id: UUID, memory_service: MemoryService):
    # Vector search for relevant facts via Neo4j
    embedding = await get_embedding(message)
    context = await memory_service.semantic_search(user_id, embedding, limit=10)
    # Generate response with citations
    response = await llm.chat(system=PROVENANCE_PROMPT, context=context)
    return ChatResponse(message=response, citations=context)
```

### 3. User Isolation

**PostgreSQL (RLS)**: Session tables scoped by user_id via Row Level Security:

```sql
CREATE POLICY "Users can only see their own data"
ON data_sources FOR ALL
USING (user_id = auth.uid());
```

**Storage**: Memory data isolated by user path: `users/{user_id}/memories/...`

### 4. Async Everything

All I/O operations use async/await:

```python
async def get_persons(user_id: UUID, memory_service: MemoryService) -> list[PersonRecord]:
    # Storage operations are async
    return await memory_service.list_persons(user_id)

async def get_user(user_id: UUID) -> User:
    # PostgreSQL operations use SQLAlchemy async
    async with get_session() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalar_one()
```

## Environment Variables

All settings are loaded from environment variables via `backend/config/settings.py` using Pydantic Settings.

### Application Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | `Continuum` | Application name |
| `APP_ENV` | `development` | Environment: `development` or `production` |
| `DEBUG` | `true` | Enable debug mode |
| `LOG_LEVEL` | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `ENABLE_BACKGROUND_WORKERS` | `true` | Enable background task workers and scheduler |

### Server Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `80` | Server port (80 for production, commonly 8000 for dev) |

### Supabase Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `SUPABASE_URL` | Yes | Supabase project URL (e.g., `https://xxx.supabase.co`) |
| `SUPABASE_ANON_KEY` | Yes | Supabase anonymous key for client access |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes | Supabase service role key for server operations |
| `DATABASE_URL` | Yes | PostgreSQL connection URL: `postgresql+asyncpg://user:pass@host:5432/db` |

### LLM Provider Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `openai` | LLM provider: `openai`, `ollama`, or `deepseek` |

#### OpenAI Settings (when LLM_PROVIDER=openai)

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | OpenAI API key (required when using OpenAI) |
| `OPENAI_MODEL` | `gpt-4-turbo-preview` | Model for chat completions |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Model for embeddings |

#### Ollama Settings (when LLM_PROVIDER=ollama)

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3` | Model for chat completions |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Model for embeddings |

#### DeepSeek Settings (when LLM_PROVIDER=deepseek)

| Variable | Default | Description |
|----------|---------|-------------|
| `DEEPSEEK_API_KEY` | - | DeepSeek API key (required when using DeepSeek) |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API base URL |
| `DEEPSEEK_MODEL` | `deepseek-chat` | Model for chat completions |
| `DEEPSEEK_EMBEDDING_MODEL` | - | Model for embeddings (empty to use OpenAI fallback) |

DeepSeek uses an OpenAI-compatible API. When `DEEPSEEK_EMBEDDING_MODEL` is empty, embeddings fall back to OpenAI if `OPENAI_API_KEY` is configured.

**Example: DeepSeek chat with OpenAI embedding fallback:**
```bash
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your-deepseek-key
DEEPSEEK_MODEL=deepseek-chat
# DEEPSEEK_EMBEDDING_MODEL is empty (default)
OPENAI_API_KEY=your-openai-key  # Used for embeddings
```

### Google OAuth Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_CLIENT_ID` | - | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | - | Google OAuth client secret |
| `GOOGLE_REDIRECT_URI` | `http://localhost:8000/api/v1/integrations/google/callback` | OAuth callback URL |

### Security Settings

| Variable | Required | Description |
|----------|----------|-------------|
| `ENCRYPTION_KEY` | **Yes** | Fernet encryption key for OAuth tokens. Generate: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `JWT_SECRET` | No | JWT secret (Supabase handles JWT validation) |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |

### CORS Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | `["http://localhost:5000", "http://localhost:8000"]` | Allowed origins for development |
| `CORS_ORIGINS_PRODUCTION` | `[]` | **Required for production**: Explicit CORS origins (no wildcards) |

Note: For Replit development, add wildcard patterns via CORS_ORIGINS:
```
CORS_ORIGINS=["http://localhost:5000", "https://*.replit.dev", "https://*.repl.co"]
```

### Storage Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `STORAGE_PROVIDER` | `supabase` | Storage provider: `supabase` or `s3` |
| `STORAGE_BUCKET` | `canonical` | Bucket name for canonical JSON files |

### Neo4j Graph Database (Optional)

| Variable | Default | Description |
|----------|---------|-------------|
| `NEO4J_URI` | - | Neo4j connection URI: `bolt://` or `neo4j+s://` |
| `NEO4J_USERNAME` | `neo4j` | Neo4j database username |
| `NEO4J_PASSWORD` | - | Neo4j database password |

Neo4j is optional. The application gracefully degrades when Neo4j is unavailable, returning empty results for graph queries.

### Frontend URL

| Variable | Default | Description |
|----------|---------|-------------|
| `FRONTEND_URL` | `http://localhost:5000` | Frontend application URL for redirects |

### Frontend (.env in frontend/)

```
VITE_SUPABASE_URL=https://xxx.supabase.co
VITE_SUPABASE_ANON_KEY=...
```

## Database Models

### PostgreSQL Tables (SQLAlchemy)

Core models in `backend/db/models/` for session and sync metadata:

- `User` - User accounts (synced with Supabase Auth)
- `DataSource` - Gmail, Calendar, Notes origins with OAuth tokens and sync state
- `Conversation` - Chat session metadata
- `Message` - Chat message history with evidence/entity references
- `UserPrompt` - Progressive capture prompts for knowledge gaps

### Canonical Memory Records (Supabase Storage)

Cognitive memory data stored as JSON files in `backend/memory/schemas/`:

- `PersonRecord` - People extracted from user's data
- `RelationshipRecord` - User's relationships with persons
- `EpisodeRecord` - Events and interactions
- `EvidenceRecord` - Source evidence with provenance tracking
- `ClaimRecord` - Factual assertions with confidence scores

Storage path pattern: `users/{user_id}/memories/{type}/{id}.json`

## Architecture Modules

### MemoryService (`backend/memory/service.py`)

Unified interface wrapping Storage + Neo4j operations:

- **Primary Entry Point**: API endpoints and workers use MemoryService for all memory operations
- **Storage as Source of Truth**: All data persisted to Supabase Storage JSON files
- **Optional Neo4j Indexing**: Records indexed in Neo4j for graph queries and semantic search
- **Graceful Degradation**: Returns empty results with warning when Neo4j unavailable

Key methods:
- `save_person()` / `get_person()` / `list_persons()` - Person CRUD
- `save_episode()` / `get_episode()` / `list_episodes()` - Episode CRUD
- `save_relationship()` / `get_relationships_for_person()` - Relationship management
- `save_evidence()` / `get_evidence_for_artifact()` - Evidence tracking
- `query_persons_by_name()` - Name-based search (Neo4j)
- `semantic_search()` - Vector similarity search (Neo4j)
- `rebuild_index()` - Rebuild Neo4j from Storage

#### Data Flow: Storage to Neo4j

```
1. API/Worker receives data
2. MemoryService.save_*() writes JSON to Storage (source of truth)
3. MemoryService indexes record in Neo4j (if available)
4. Queries read from Storage; searches use Neo4j
5. rebuild_index() can reconstruct Neo4j from Storage at any time
```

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

### Extractors (`backend/extractors/`)

LLM-powered entity extraction pipeline that transforms raw artifacts (emails, calendar events, contacts) into canonical memory records with full provenance tracking.

- **PersonExtractor** (`person.py`)
  - Extract Person entities from contacts, emails, and calendar events
  - Uses LLM analysis via `PersonLLMExtractor` (`person_llm.py`)
  - Creates PersonRecord, EvidenceRecord, and ClaimRecord for each person
  - Automatically indexes in Neo4j via MemoryService

- **EventExtractor** (`event.py`)
  - Extract Episode records from calendar and email data
  - Structured extraction for calendar events (no LLM needed)
  - LLM extraction for unstructured content via `EventLLMExtractor` (`event_llm.py`)
  - Creates episodes with participants, locations, and time information

- **FactExtractor** (`fact.py`)
  - Extract semantic knowledge facts from user content
  - Uses LLM analysis via `FactLLMExtractor` (`fact_llm.py`)
  - Graph operations via `FactGraphOperations` (`fact_graph.py`)
  - Creates SemanticKnowledgeRecord and EvidenceRecord pairs

- **RelationshipExtractor** (`relationship.py`)
  - Extract relationships between user and people (colleague, friend, family, etc.)
  - Uses LLM to analyze content and identify relationship types
  - Graph operations via `RelationshipGraphOps` (`relationship_graph.py`)
  - Creates RelationshipRecord with trust level and emotional valence

#### Extraction Pipeline Flow

```
1. Sync service fetches raw data from integration (Gmail, Calendar, etc.)
2. Raw JSON stored in Storage: users/{user_id}/raw/{type}/{id}.json
3. Extractor reads raw data and processes with LLM
4. Canonical records created (Person, Episode, Fact, Relationship)
5. Records saved via MemoryService (Storage + Neo4j indexing)
6. Evidence records link canonical records back to source artifacts
```

Key methods per extractor:
- `extract_from_raw()` - Main entry point for extraction
- `process_for_user()` - Batch process multiple artifacts

For detailed guidance, see `backend/extractors/AGENTS.md`.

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

### Query/Retrieval (`backend/query/`)

RAG (Retrieval-Augmented Generation) system for evidence-backed query responses:

- **RetrievalOrchestrator** (`retriever.py`)
  - Main orchestrator for query processing
  - Coordinates query analysis, evidence retrieval, and response generation
  - Uses lazy initialization for all dependencies (LLM, Neo4j, Storage, MemoryService)
  - Provides specialized queries: `who_is()`, `how_do_i_know()`
  - Returns `QueryResult` with answer, citations, entities, and confidence

- **QueryAnalyzer** (`analysis.py`)
  - Uses LLM to understand user query intent
  - Extracts: query_type, entities, relationships, time_context
  - Determines if semantic search is needed
  - Query types: who_is, what_is, when, where, how, relationship, event, general

- **EvidenceRetriever** (`evidence.py`)
  - Retrieves relevant evidence from Neo4j knowledge graph
  - Multiple retrieval strategies:
    - Entity lookups by name
    - Relationship queries between entities
    - Episode/event queries with time filtering
    - Semantic knowledge (claim) queries
    - Vector semantic search fallback via MemoryService
  - Deduplicates evidence by source_id

- **Graph Queries** (`graph_queries.py`)
  - Pure functions for Neo4j Cypher queries
  - `lookup_entity_by_name()` - Case-insensitive entity search
  - `query_relationships()` - Find relationships involving entities
  - `query_episodes()` - Get events related to entities
  - `query_semantic_knowledge()` - Query claims and facts

- **ResponseGenerator** (`response.py`)
  - Generates evidence-backed responses using LLM
  - Formats evidence for LLM context
  - Builds `Citation` objects from evidence
  - Calculates confidence from evidence scores

#### RAG Flow: Query to Response

```
1. User sends query via chat endpoint
2. QueryAnalyzer extracts intent (query_type, entities, relationships)
3. EvidenceRetriever fetches evidence using multiple strategies:
   - Entity lookups for mentioned names
   - Relationship queries for "how do I know" type questions
   - Episode queries for "when" type questions
   - Semantic search for general queries
4. ResponseGenerator formats evidence and generates response with LLM
5. Returns QueryResult with answer, citations, and confidence
```

Key data classes:
- `Citation` - Source reference with type, ID, excerpt, confidence
- `QueryResult` - Complete response with answer, citations, entities, confidence

### Services (`backend/services/`)

Business logic services for background processing, progressive capture, and data synchronization.

- **BackgroundSync** (`background_sync.py`)
  - Trigger async sync jobs without blocking OAuth callbacks
  - Retry logic with configurable max retries and delay
  - Task tracking for monitoring running sync operations
  - Graceful handling of OAuth re-authentication errors
  - Key functions:
    - `trigger_background_sync()` - Fire-and-forget sync trigger
    - `is_sync_running_for_user()` - Check if sync in progress
    - `cancel_sync_for_user()` - Cancel running sync task

- **ConfidenceScoringService** (`confidence.py`)
  - Facade for progressive capture confidence operations
  - Delegates to specialized modules:
    - `PromptGenerator` (`confidence_prompts.py`) - Find low-confidence entities and generate prompts
    - `AnswerApplicator` (`confidence_apply.py`) - Apply user answers to Neo4j graph
  - Key methods:
    - `get_low_confidence_entities()` - Query entities below confidence threshold
    - `get_untyped_relationships()` - Find relationships without proper type
    - `find_potential_duplicates()` - Identify duplicate entities by name similarity
    - `generate_prompts_for_user()` - Create prompts for all low-confidence areas
    - `apply_answer_to_graph()` - Apply user's answer to update graph

- **PromptQueueService** (`prompt_queue.py`)
  - Manages the lifecycle of progressive capture prompts
  - Prompt types: relationship, significance, confirmation, disambiguation, preference
  - Each prompt type has predefined question templates and answer options
  - Key methods:
    - `get_pending_prompts()` - Paginated list of pending prompts
    - `create_prompt()` / `create_prompt_from_template()` - Create new prompts
    - `respond_to_prompt()` - Record user's answer
    - `skip_prompt()` - Defer prompt for later (configurable delay)
    - `dismiss_prompt()` - Permanently dismiss a prompt
    - `expire_old_prompts()` - Clean up expired prompts
    - `get_prompt_stats()` - Statistics by status and type

- **Sync Module** (`sync/`)
  - Orchestrates data synchronization from external sources
  - **SyncWorker** (`__init__.py`) - Main sync orchestrator
    - Sync all connected sources for a user
    - Individual source type sync (gmail, calendar, contacts)
    - Continuous background sync loop with configurable interval
    - State tracking via PostgreSQL (data_sources table)
    - Fire-and-forget extraction after successful sync
  - **Gmail Sync** (`gmail_sync.py`) - Gmail message synchronization
    - Incremental sync using Gmail history API
    - Full sync fallback when history expires
  - **Calendar Sync** (`calendar_sync.py`) - Google Calendar event sync
  - **Contacts Sync** (`contacts_sync.py`) - Google Contacts sync
  - **Models** (`models.py`) - Data models: SyncResult, GmailMessage, CalendarEvent, Contact

#### Sync Flow: Data Source to Memory

```
1. OAuth callback or manual trigger initiates sync
2. BackgroundSync.trigger_background_sync() creates async task
3. SyncWorker.sync_user_sources() fetches data via Google APIs
4. Raw data written to Storage (gmail_sync, calendar_sync, contacts_sync)
5. Sync status updated in data_sources table
6. Extraction task created for entity extraction pipeline
7. Entities indexed in Neo4j for search/retrieval
```

### Workers (`backend/workers/`)

Background task execution system using asyncio for non-blocking operations.

- **Base Infrastructure** (`base.py`)
  - `TaskStatus` enum: PENDING, RUNNING, COMPLETED, FAILED, CANCELLED
  - `Task` dataclass with retry support and status tracking
  - `TaskRegistry` for registering and looking up task handlers
  - `BackgroundWorker` class for async task execution
    - Manages task queue with configurable concurrency
    - Automatic retry logic (configurable max_retries)
    - Graceful shutdown with task cancellation
    - Key methods:
      - `start()` / `stop()` - Worker lifecycle
      - `submit(task_name, *args, **kwargs)` - Submit task for execution
      - `get_task_status(task_id)` - Check task status
  - Global `task_registry` instance for task handler registration

- **Scheduler** (`scheduler.py`)
  - `ScheduledTask` for recurring tasks at intervals
  - `DeferredTask` for one-time delayed execution
  - `TaskScheduler` class for cron-like scheduling
    - Manages periodic and deferred tasks
    - Key methods:
      - `schedule(task_name, interval_seconds)` - Add periodic task
      - `schedule_hourly()` / `schedule_daily()` / `schedule_every_minutes()` - Convenience methods
      - `defer(task_name, delay_seconds)` - Schedule one-time delayed task
      - `cancel_scheduled()` / `cancel_deferred()` - Remove scheduled tasks
      - `enable_scheduled()` / `disable_scheduled()` - Toggle task state

- **Task Implementations** (`tasks/`)
  - `__init__.py` - `register_all_tasks()` registers all task handlers
  - **Sync Tasks** (`sync.py`, `sync_google.py`, `sync_extraction.py`)
    - `sync.all_users` - Periodic sync for users with stale data sources
    - `sync.google_full` / `sync.google_incremental` - Full or incremental Google sync
    - `sync.gmail` / `sync.calendar` / `sync.contacts` - Individual service sync
    - `sync.process_extraction` - Extract entities from raw artifacts
    - `run_extraction()` - Queue extraction tasks for raw items
  - **Cleanup Tasks** (`cleanup.py`)
    - `cleanup.expire_prompts` - Expire prompts past their expiration date
    - `cleanup.purge_old_events` - Purge old event logs (placeholder)
    - `cleanup.clean_stale_sessions` - Clean stale user sessions (placeholder)
    - `cleanup.vacuum_embeddings` - Remove orphaned embeddings
  - **Graph Tasks** (`graph.py`)
    - `graph.rebuild_user` - Rebuild Neo4j index for a user
    - `graph.index_record` - Index a single record in the graph
    - `graph.create_relationship` - Create a graph relationship
    - `graph.infer_relationships` - Infer relationships from co-occurrence
    - `graph.optimize_indexes` - Optimize Neo4j indexes

#### Worker Lifecycle

```
1. Application startup registers task handlers via register_all_tasks()
2. BackgroundWorker.start() begins processing queue
3. TaskScheduler.start() begins checking scheduled/deferred tasks
4. Tasks submitted via worker.submit() or scheduler.schedule()
5. Worker executes tasks with concurrency limits and retry logic
6. On shutdown, worker.stop() cancels running tasks gracefully
```

#### Task Registration Pattern

```python
from backend.workers.base import task_registry

@task_registry.register("my_namespace.my_task")
async def my_task(user_id: str, **kwargs) -> dict:
    """Task handlers are async functions."""
    # Perform work...
    return {"status": "completed"}

# Submit task for execution
await worker.submit("my_namespace.my_task", user_id="abc-123")
```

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
