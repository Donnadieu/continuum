# API Routes Reference

Patterns for FastAPI route development in Continuum.

## Route Structure

```python
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Annotated
from uuid import UUID

router = APIRouter(prefix="/entities", tags=["entities"])
```

## Dependency Injection

### Auth Dependency

```python
from backend.middleware.auth import get_current_user
from backend.db.models.user import User

@router.get("/me")
async def get_me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)
```

### Service Dependencies

```python
from backend.services.entity_service import EntityService

async def get_entity_service(
    session: AsyncSession = Depends(get_db_session),
    memory_service: MemoryService = Depends(get_memory_service),
) -> EntityService:
    return EntityService(
        repository=EntityRepository(session),
        memory_service=memory_service,
    )

@router.get("/{entity_id}")
async def get_entity(
    entity_id: UUID,
    user: User = Depends(get_current_user),
    service: EntityService = Depends(get_entity_service),
) -> EntityResponse:
    entity = await service.get_entity(entity_id, user.id)
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    return EntityResponse.model_validate(entity)
```

## Request/Response Patterns

### Path Parameters

```python
@router.get("/{entity_id}")
async def get_entity(entity_id: UUID) -> EntityResponse:
    ...
```

### Query Parameters

```python
@router.get("/")
async def list_entities(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    entity_type: str | None = Query(default=None),
) -> list[EntityResponse]:
    ...
```

### Request Body

```python
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_entity(
    data: EntityCreate,
    user: User = Depends(get_current_user),
) -> EntityResponse:
    ...
```

## Error Handling

### HTTP Exceptions

```python
from fastapi import HTTPException, status

# 404 Not Found
raise HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Entity not found"
)

# 400 Bad Request
raise HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Invalid entity type"
)

# 403 Forbidden
raise HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail="Not authorized to access this resource"
)

# 409 Conflict
raise HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="Entity already exists"
)
```

### Custom Exception Handlers

```python
from fastapi import Request
from fastapi.responses import JSONResponse

class EntityNotFoundError(Exception):
    def __init__(self, entity_id: UUID):
        self.entity_id = entity_id

@app.exception_handler(EntityNotFoundError)
async def entity_not_found_handler(request: Request, exc: EntityNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"detail": f"Entity {exc.entity_id} not found"}
    )
```

## Streaming Responses

### NDJSON Streaming

```python
from fastapi.responses import StreamingResponse
import json

@router.post("/stream")
async def stream_chat(
    request: ChatRequest,
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    async def generate():
        async for chunk in chat_service.stream_response(request):
            yield json.dumps(chunk) + "\n"

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson"
    )
```

## File Uploads

```python
from fastapi import UploadFile, File

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> dict:
    contents = await file.read()
    # Process file...
    return {"filename": file.filename, "size": len(contents)}
```

## Background Tasks

```python
from fastapi import BackgroundTasks

@router.post("/sync")
async def trigger_sync(
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
) -> dict:
    background_tasks.add_task(sync_user_data, user.id)
    return {"status": "sync_started"}
```

## Response Models

### Single Item

```python
@router.get("/{id}", response_model=EntityResponse)
async def get_entity(id: UUID) -> EntityResponse:
    ...
```

### List with Pagination

```python
class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int

@router.get("/", response_model=PaginatedResponse[EntityResponse])
async def list_entities(
    limit: int = 50,
    offset: int = 0,
) -> PaginatedResponse[EntityResponse]:
    ...
```

## Route Registration

```python
# api/v1/__init__.py
from fastapi import APIRouter
from .routes import auth, entities, chat

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(entities.router)
api_router.include_router(chat.router)

# main.py
from backend.api.v1 import api_router
app.include_router(api_router)
```
