"""LinkedIn integration endpoints."""

from datetime import datetime
from typing import Annotated, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


# Response schema
class DataSourceResponse(BaseModel):
    """Connected data source info."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    source_type: str = Field(serialization_alias="sourceType")
    last_sync_at: Optional[datetime] = Field(default=None, serialization_alias="lastSyncAt")
    sync_status: str = Field(serialization_alias="syncStatus")
    created_at: datetime = Field(serialization_alias="createdAt")
    # Extraction status fields
    extraction_status: str = Field(default="pending", serialization_alias="extractionStatus")
    last_extraction_at: Optional[datetime] = Field(default=None, serialization_alias="lastExtractionAt")
    extraction_error: Optional[str] = Field(default=None, serialization_alias="extractionError")
    items_extracted: int = Field(default=0, serialization_alias="itemsExtracted")


@router.post("/linkedin/import", response_model=DataSourceResponse)
async def import_linkedin_data(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    content: str = Body(..., embed=True, description="LinkedIn profile or connections data"),
    import_type: str = Body(default="profile", embed=True, description="Type of import: profile or connections"),
) -> DataSourceResponse:
    """
    Import LinkedIn data via paste.

    Users can paste their LinkedIn profile information or exported connections.
    """
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)
    source_type = "linkedin_import"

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

    # TODO: Parse and store the LinkedIn content as RawArtifact
    logger.info(
        "LinkedIn data imported",
        user_id=str(current_user.id),
        import_type=import_type,
        content_length=len(content),
    )

    return DataSourceResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=data_source.sync_status,
        created_at=data_source.created_at,
    )
