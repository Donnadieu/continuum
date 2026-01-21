"""Manual notes integration endpoints."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger(__name__)
router = APIRouter()


# Response schema
class DataSourceResponse(BaseModel):
    """Connected data source info."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    source_type: str = Field(serialization_alias="sourceType")
    last_sync_at: datetime | None = Field(default=None, serialization_alias="lastSyncAt")
    sync_status: str = Field(serialization_alias="syncStatus")
    created_at: datetime = Field(serialization_alias="createdAt")
    # Extraction status fields
    extraction_status: str = Field(default="pending", serialization_alias="extractionStatus")
    last_extraction_at: datetime | None = Field(default=None, serialization_alias="lastExtractionAt")
    extraction_error: str | None = Field(default=None, serialization_alias="extractionError")
    items_extracted: int = Field(default=0, serialization_alias="itemsExtracted")


def create_raw_artifact_from_note(
    content: str,
    user_id: str,
    title: str | None = None,
) -> dict:
    """Create a raw artifact dict from manual notes.

    Args:
        content: The note content text
        user_id: User ID who owns the data
        title: Optional title for the note

    Returns:
        Dictionary representing a raw artifact for extraction
    """
    artifact_id = str(uuid4())

    # Build content string for extraction
    content_parts = []
    if title:
        content_parts.append(f"Manual Note: {title}")
        content_parts.append("")  # Blank line separator
    content_parts.append(content)

    full_content = "\n".join(content_parts)

    return {
        "id": artifact_id,
        "source_type": "manual_notes",
        "source_integration": "manual",
        "content": full_content,
        "body": full_content,  # For extractor compatibility
        "metadata": {
            "title": title,
            "char_count": len(content),
        },
        "user_id": user_id,
        "created_at": datetime.now(UTC).isoformat(),
    }


async def store_and_trigger_extraction(
    user_id: UUID,
    data_source_id: UUID,
    raw_items: list[dict],
    storage: StorageService,
) -> None:
    """Store raw items and trigger extraction pipeline.

    Args:
        user_id: User UUID
        data_source_id: Data source UUID for tracking
        raw_items: List of raw artifact dictionaries
        storage: Storage service for writing raw data
    """
    from backend.services.sync import _run_extraction_background

    # Store each raw item
    for item in raw_items:
        artifact_id = item.get("id", str(uuid4()))
        await storage.write_raw_data(
            user_id=user_id,
            data_type="manual_notes",
            data_id=artifact_id,
            data=item,
        )

    # Trigger extraction in background
    task_id = str(uuid4())
    asyncio.create_task(
        _run_extraction_background(
            user_id=str(user_id),
            source_type="manual_notes",
            data_source_id=data_source_id,
            raw_items=raw_items,
            task_id=task_id,
        )
    )

    logger.info(
        "Manual notes extraction triggered",
        user_id=str(user_id),
        items_count=len(raw_items),
        task_id=task_id,
    )


@router.post("/manual-notes", response_model=DataSourceResponse)
async def add_manual_notes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    content: str = Body(..., embed=True, description="Manual notes content"),
    title: str | None = Body(
        default=None,
        embed=True,
        description="Optional title for the note",
    ),
) -> DataSourceResponse:
    """
    Add manual notes as a data source.

    Users can add personal notes, context, or any text information.
    The content will be processed through the extraction pipeline to identify
    people, relationships, and facts.

    Args:
        content: The note content to store and process
        title: Optional title for the note

    Returns:
        DataSourceResponse with the created/updated data source information
    """
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)
    source_type = "manual_notes"

    # Check if source already exists
    existing = await repo.get_by_type(current_user.id, source_type)

    if existing:
        # Update existing source
        data_source = await repo.mark_sync_complete(existing)
    else:
        # Create new source
        data_source = await repo.create_data_source(
            user_id=current_user.id,
            source_type=source_type,
            sync_status="completed",
        )

    await db.commit()

    # Create raw artifact from the note content
    user_id_str = str(current_user.id)
    raw_artifact = create_raw_artifact_from_note(content, user_id_str, title)
    raw_items = [raw_artifact]

    # Store raw data and trigger extraction
    storage = get_storage_service()
    await store_and_trigger_extraction(
        user_id=current_user.id,
        data_source_id=data_source.id,
        raw_items=raw_items,
        storage=storage,
    )

    logger.info(
        "Manual notes added",
        user_id=user_id_str,
        content_length=len(content),
        title=title,
        artifact_id=raw_artifact.get("id"),
    )

    return DataSourceResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=data_source.sync_status,
        created_at=data_source.created_at,
        extraction_status=data_source.extraction_status or "pending",
        last_extraction_at=data_source.last_extraction_at,
        extraction_error=data_source.extraction_error,
        items_extracted=data_source.items_extracted or 0,
    )
