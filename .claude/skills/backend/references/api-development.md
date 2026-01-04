# API Development in Continuum

**Read this file when:** Building REST APIs, creating FastAPI routes, working
with Pydantic schemas, handling authentication

This guide covers building REST APIs using FastAPI, Pydantic validation,
authentication patterns, and response handling.

## API Architecture

Continuum APIs are organized by resource in the `backend/api/v1/` directory:

```
backend/api/
├── __init__.py
├── deps.py              # Shared dependencies (auth, db session)
└── v1/
    ├── __init__.py      # Router aggregation
    ├── auth.py          # Authentication endpoints
    ├── chat.py          # Chat/RAG endpoints
    ├── entities.py      # Entity CRUD
    ├── facts.py         # Facts with evidence
    ├── sources.py       # Data source management
    └── schemas/
        ├── __init__.py
        ├── auth.py      # Auth request/response models
        ├── chat.py      # Chat models
        └── entities.py  # Entity models
```

## FastAPI App Structure

Main application setup in `backend/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1 import api_router
from backend.config import settings

app = FastAPI(
    title="Continuum API",
    description="AI-powered personal context platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")
```

## Creating a FastAPI Route File

### Basic Route Structure

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from backend.api.deps import get_session, get_current_user_id
from backend.api.v1.schemas.entities import EntityCreate, EntityResponse

router = APIRouter(prefix="/entities", tags=["entities"])


@router.get("/", response_model=list[EntityResponse])
async def list_entities(
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
    skip: int = 0,
    limit: int = 100,
):
    """List all entities for the current user."""
    result = await session.execute(
        select(Entity)
        .where(Entity.user_id == user_id)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.post("/", response_model=EntityResponse, status_code=status.HTTP_201_CREATED)
async def create_entity(
    data: EntityCreate,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    """Create a new entity."""
    entity = Entity(user_id=user_id, **data.model_dump())
    session.add(entity)
    await session.commit()
    await session.refresh(entity)
    return entity
```

### Router Aggregation

In `backend/api/v1/__init__.py`:

```python
from fastapi import APIRouter

from backend.api.v1 import auth, chat, entities, facts, sources

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(entities.router)
api_router.include_router(facts.router)
api_router.include_router(sources.router)
```

## Pydantic Schema Patterns

### Base Schema Pattern

```python
from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime


class EntityBase(BaseModel):
    """Base fields shared by create and response."""
    name: str = Field(..., min_length=1, max_length=255)
    entity_type: str = Field(..., description="Type: person, project, place")
    metadata: dict | None = Field(default=None, description="Additional attributes")


class EntityCreate(EntityBase):
    """Schema for creating an entity."""
    pass


class EntityUpdate(BaseModel):
    """Schema for partial updates (all fields optional)."""
    name: str | None = Field(None, min_length=1, max_length=255)
    entity_type: str | None = None
    metadata: dict | None = None


class EntityResponse(EntityBase):
    """Schema for entity responses."""
    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
```

### Response with Nested Objects

```python
class EvidenceResponse(BaseModel):
    id: UUID
    source_id: UUID
    excerpt: str
    confidence: float

    model_config = {"from_attributes": True}


class EntityWithEvidence(EntityResponse):
    """Entity with all supporting evidence."""
    evidence: list[EvidenceResponse]
```

### Paginated Response

```python
from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    skip: int
    limit: int
```

## Dependency Injection

### Database Session

```python
# backend/api/deps.py
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.session import async_session_maker


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

### Authentication

```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from uuid import UUID

from backend.config import settings

security = HTTPBearer()


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UUID:
    """Extract user ID from Supabase JWT."""
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        return UUID(payload["sub"])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
```

### Optional Authentication

```python
async def get_optional_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> UUID | None:
    """Extract user ID if token provided, else None."""
    if not credentials:
        return None
    try:
        payload = jwt.decode(...)
        return UUID(payload["sub"])
    except JWTError:
        return None
```

## Error Handling

### Standard Error Responses

```python
from fastapi import HTTPException, status


# 400 Bad Request
raise HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Invalid entity type",
)

# 401 Unauthorized
raise HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
)

# 403 Forbidden
raise HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail="Not authorized to access this resource",
)

# 404 Not Found
raise HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail=f"Entity {entity_id} not found",
)

# 422 Unprocessable Entity
raise HTTPException(
    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
    detail="Unable to process request",
)
```

### Custom Exception Handler

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.core.exceptions import ProvenanceError

app = FastAPI()


@app.exception_handler(ProvenanceError)
async def provenance_error_handler(request: Request, exc: ProvenanceError):
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc), "type": "provenance_error"},
    )
```

## Request Validation

### Path Parameters

```python
@router.get("/{entity_id}")
async def get_entity(
    entity_id: UUID,  # Automatically validated as UUID
):
    pass
```

### Query Parameters

```python
from enum import Enum
from fastapi import Query


class EntityType(str, Enum):
    person = "person"
    project = "project"
    place = "place"


@router.get("/")
async def list_entities(
    entity_type: EntityType | None = None,  # Optional enum filter
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, le=1000),  # Max 1000
):
    pass
```

### Request Body Validation

```python
from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: UUID | None = None

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Message cannot be empty or whitespace only")
        return v.strip()
```

## Response Patterns

### Single Item

```python
@router.get("/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: UUID,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    result = await session.execute(
        select(Entity).where(Entity.id == entity_id, Entity.user_id == user_id)
    )
    entity = result.scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    return entity
```

### List Response

```python
@router.get("/", response_model=list[EntityResponse])
async def list_entities(
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    result = await session.execute(
        select(Entity).where(Entity.user_id == user_id)
    )
    return result.scalars().all()
```

### No Content Response

```python
@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entity(
    entity_id: UUID,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    result = await session.execute(
        select(Entity).where(Entity.id == entity_id, Entity.user_id == user_id)
    )
    entity = result.scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    await session.delete(entity)
    return None
```

## Chat/RAG Endpoint Example

```python
from backend.api.v1.schemas.chat import ChatRequest, ChatResponse, Citation
from backend.agents.retrieval import RetrievalAgent


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    """Chat with RAG - returns response with citations."""
    agent = RetrievalAgent(session, user_id)

    response, citations = await agent.query(
        message=request.message,
        conversation_id=request.conversation_id,
    )

    return ChatResponse(
        message=response,
        citations=citations,
        conversation_id=request.conversation_id,
    )
```

## Testing API Endpoints

### Basic Test Pattern

```python
import pytest
from httpx import AsyncClient
from backend.main import app


@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def auth_headers(test_user_token: str) -> dict:
    return {"Authorization": f"Bearer {test_user_token}"}


@pytest.mark.asyncio
async def test_list_entities(client: AsyncClient, auth_headers: dict):
    response = await client.get("/api/v1/entities/", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_create_entity(client: AsyncClient, auth_headers: dict):
    response = await client.post(
        "/api/v1/entities/",
        json={"name": "Test Entity", "entity_type": "person"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Entity"
    assert "id" in data


@pytest.mark.asyncio
async def test_unauthorized_access(client: AsyncClient):
    response = await client.get("/api/v1/entities/")
    assert response.status_code == 401
```

## Best Practices Summary

1. **Use dependency injection** - For session, auth, and shared logic
2. **Define Pydantic schemas** - For all requests/responses (no raw dicts)
3. **Use proper status codes** - 201 for create, 204 for delete
4. **Validate user ownership** - Always filter by user_id
5. **Keep routes thin** - Business logic goes in services/agents
6. **Document endpoints** - Use docstrings (shown in OpenAPI docs)
7. **Use tags** - For route grouping in API docs
8. **Handle errors consistently** - Use HTTPException with clear messages
9. **Test all paths** - Success, error, and edge cases
