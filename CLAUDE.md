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
│   └── integrations/       # External APIs (Google, etc.)
├── frontend/               # React app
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

```
POST   /api/v1/auth/login       # Login (returns JWT)
POST   /api/v1/chat             # Chat with RAG
GET    /api/v1/entities         # List entities
GET    /api/v1/entities/{id}    # Entity details
GET    /api/v1/facts            # List facts with evidence
POST   /api/v1/ingest           # Ingest source data
GET    /api/v1/sources          # List data sources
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
