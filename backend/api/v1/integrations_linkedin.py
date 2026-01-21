"""LinkedIn integration endpoints."""

import asyncio
import csv
import io
import re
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


class LinkedInConnection(BaseModel):
    """Parsed LinkedIn connection data."""

    first_name: str
    last_name: str
    email: str | None = None
    company: str | None = None
    position: str | None = None
    connected_on: datetime | None = None


def parse_linkedin_connections_csv(content: str) -> list[LinkedInConnection]:
    """Parse LinkedIn connections CSV export.

    LinkedIn exports connections as CSV with columns like:
    First Name, Last Name, Email Address, Company, Position, Connected On

    Args:
        content: CSV content as string

    Returns:
        List of parsed LinkedInConnection objects
    """
    connections = []

    # Skip notes at the beginning of LinkedIn exports (usually empty lines or comments)
    lines = content.strip().split("\n")
    csv_start = 0
    for i, line in enumerate(lines):
        # Look for header row with First Name
        if "First Name" in line or "first name" in line.lower():
            csv_start = i
            break

    csv_content = "\n".join(lines[csv_start:])

    try:
        reader = csv.DictReader(io.StringIO(csv_content))

        for row in reader:
            # Handle various LinkedIn CSV column name formats
            first_name = (
                row.get("First Name")
                or row.get("first name")
                or row.get("FirstName")
                or ""
            ).strip()

            last_name = (
                row.get("Last Name")
                or row.get("last name")
                or row.get("LastName")
                or ""
            ).strip()

            # Skip rows without names
            if not first_name and not last_name:
                continue

            email = (
                row.get("Email Address")
                or row.get("email address")
                or row.get("Email")
                or row.get("email")
            )
            if email:
                email = email.strip()
                # Validate email format
                if "@" not in email:
                    email = None

            company = (
                row.get("Company")
                or row.get("company")
                or row.get("Organization")
                or row.get("organization")
            )
            if company:
                company = company.strip() or None

            position = (
                row.get("Position")
                or row.get("position")
                or row.get("Title")
                or row.get("title")
            )
            if position:
                position = position.strip() or None

            connected_on = None
            connected_str = (
                row.get("Connected On")
                or row.get("connected on")
                or row.get("ConnectedOn")
            )
            if connected_str:
                connected_str = connected_str.strip()
                # Try various date formats LinkedIn might use
                # Note: Variations of month-day-year order and separators
                for fmt in [
                    "%d %b %Y",     # 15 Jan 2024
                    "%b %d, %Y",    # Jan 15, 2024
                    "%b %d,%Y",     # Jan 15,2024 (no space)
                    "%Y-%m-%d",     # 2024-01-15
                    "%m/%d/%Y",     # 01/15/2024
                    "%d/%m/%Y",     # 15/01/2024
                ]:
                    try:
                        connected_on = datetime.strptime(connected_str, fmt).replace(
                            tzinfo=UTC
                        )
                        break
                    except ValueError:
                        continue

            connections.append(
                LinkedInConnection(
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    company=company,
                    position=position,
                    connected_on=connected_on,
                )
            )

    except csv.Error as e:
        logger.warning("Failed to parse LinkedIn CSV", error=str(e))

    return connections


def parse_linkedin_profile(content: str) -> dict:
    """Parse LinkedIn profile data (text or HTML).

    Extracts profile information from pasted LinkedIn profile content.
    Handles both plain text and HTML formats.

    Args:
        content: Profile content as string (text or HTML)

    Returns:
        Dictionary with extracted profile fields
    """
    profile: dict = {
        "name": None,
        "headline": None,
        "company": None,
        "position": None,
        "location": None,
        "about": None,
        "connections": [],
    }

    # Strip HTML tags if present, preserving newlines
    # Replace closing tags with newlines to preserve structure
    clean_content = re.sub(r"</[^>]+>", "\n", content)
    clean_content = re.sub(r"<[^>]+>", " ", clean_content)
    # Normalize whitespace within lines but preserve newlines
    lines_raw = clean_content.split("\n")
    lines = []
    for line in lines_raw:
        # Normalize spaces within each line
        normalized = re.sub(r"\s+", " ", line).strip()
        if normalized:
            lines.append(normalized)

    # Try to extract structured information
    for line in lines:
        line_lower = line.lower()

        # Name is often the first significant line or after "Name:"
        if "name:" in line_lower:
            profile["name"] = line.split(":", 1)[1].strip()
        elif (
            not profile["name"]
            and 2 < len(line) < 100
            and not any(
                keyword in line_lower
                for keyword in [
                    "linkedin",
                    "profile",
                    "connections",
                    "experience",
                    "education",
                ]
            )
        ):
            # First reasonable-length line could be the name
            profile["name"] = line

        # Headline/title
        if "headline:" in line_lower or "title:" in line_lower:
            profile["headline"] = line.split(":", 1)[1].strip()

        # Current company
        if "company:" in line_lower or "organization:" in line_lower:
            profile["company"] = line.split(":", 1)[1].strip()

        # Position
        if "position:" in line_lower or "role:" in line_lower:
            profile["position"] = line.split(":", 1)[1].strip()

        # Location
        if "location:" in line_lower:
            profile["location"] = line.split(":", 1)[1].strip()

        # About/Summary
        if "about:" in line_lower or "summary:" in line_lower:
            profile["about"] = line.split(":", 1)[1].strip()

    return profile


def create_raw_artifact_from_connection(
    connection: LinkedInConnection,
    user_id: str,
) -> dict:
    """Create a raw artifact dict from a LinkedIn connection.

    Args:
        connection: Parsed LinkedIn connection
        user_id: User ID who owns the data

    Returns:
        Dictionary representing a raw artifact for extraction
    """
    artifact_id = str(uuid4())
    full_name = f"{connection.first_name} {connection.last_name}".strip()

    # Build content string for extraction
    content_parts = [f"LinkedIn Connection: {full_name}"]
    if connection.email:
        content_parts.append(f"Email: {connection.email}")
    if connection.company:
        content_parts.append(f"Company: {connection.company}")
    if connection.position:
        content_parts.append(f"Position: {connection.position}")
    if connection.connected_on:
        content_parts.append(f"Connected: {connection.connected_on.isoformat()}")

    return {
        "id": artifact_id,
        "source_type": "linkedin_import",
        "source_integration": "linkedin",
        "content": "\n".join(content_parts),
        "body": "\n".join(content_parts),  # For extractor compatibility
        "metadata": {
            "full_name": full_name,
            "first_name": connection.first_name,
            "last_name": connection.last_name,
            "email": connection.email,
            "company": connection.company,
            "position": connection.position,
            "connected_on": (
                connection.connected_on.isoformat() if connection.connected_on else None
            ),
        },
        "user_id": user_id,
        "created_at": datetime.now(UTC).isoformat(),
    }


def create_raw_artifact_from_profile(
    profile: dict,
    user_id: str,
) -> dict:
    """Create a raw artifact dict from a LinkedIn profile.

    Args:
        profile: Parsed profile dictionary
        user_id: User ID who owns the data

    Returns:
        Dictionary representing a raw artifact for extraction
    """
    artifact_id = str(uuid4())

    # Build content string for extraction
    content_parts = []
    if profile.get("name"):
        content_parts.append(f"LinkedIn Profile: {profile['name']}")
    if profile.get("headline"):
        content_parts.append(f"Headline: {profile['headline']}")
    if profile.get("company"):
        content_parts.append(f"Company: {profile['company']}")
    if profile.get("position"):
        content_parts.append(f"Position: {profile['position']}")
    if profile.get("location"):
        content_parts.append(f"Location: {profile['location']}")
    if profile.get("about"):
        content_parts.append(f"About: {profile['about']}")

    return {
        "id": artifact_id,
        "source_type": "linkedin_import",
        "source_integration": "linkedin",
        "content": "\n".join(content_parts),
        "body": "\n".join(content_parts),  # For extractor compatibility
        "metadata": profile,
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
            data_type="linkedin",
            data_id=artifact_id,
            data=item,
        )

    # Trigger extraction in background
    task_id = str(uuid4())
    asyncio.create_task(
        _run_extraction_background(
            user_id=str(user_id),
            source_type="linkedin_import",
            data_source_id=data_source_id,
            raw_items=raw_items,
            task_id=task_id,
        )
    )

    logger.info(
        "LinkedIn extraction triggered",
        user_id=str(user_id),
        items_count=len(raw_items),
        task_id=task_id,
    )


@router.post("/linkedin/import", response_model=DataSourceResponse)
async def import_linkedin_data(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    content: str = Body(..., embed=True, description="LinkedIn profile or connections data"),
    import_type: str = Body(
        default="profile",
        embed=True,
        description="Type of import: profile or connections",
    ),
) -> DataSourceResponse:
    """
    Import LinkedIn data via paste.

    Users can paste their LinkedIn profile information or exported connections CSV.

    - For connections: Paste the CSV content from LinkedIn's "Export connections" feature
    - For profile: Paste the profile text/HTML from a LinkedIn profile page

    The content will be parsed to extract person entities with name, title, and company.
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

    # Parse content based on import type
    raw_items = []
    user_id_str = str(current_user.id)

    if import_type == "connections":
        # Parse connections CSV
        connections = parse_linkedin_connections_csv(content)
        logger.info(
            "Parsed LinkedIn connections",
            user_id=user_id_str,
            count=len(connections),
        )

        for conn in connections:
            raw_items.append(create_raw_artifact_from_connection(conn, user_id_str))

    else:  # profile
        # Parse profile data
        profile = parse_linkedin_profile(content)
        logger.info(
            "Parsed LinkedIn profile",
            user_id=user_id_str,
            name=profile.get("name"),
        )

        if profile.get("name") or any(profile.values()):
            raw_items.append(create_raw_artifact_from_profile(profile, user_id_str))

    # Store raw data and trigger extraction if we have items
    if raw_items:
        storage = get_storage_service()
        await store_and_trigger_extraction(
            user_id=current_user.id,
            data_source_id=data_source.id,
            raw_items=raw_items,
            storage=storage,
        )

    logger.info(
        "LinkedIn data imported",
        user_id=user_id_str,
        import_type=import_type,
        content_length=len(content),
        items_created=len(raw_items),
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
