"""Export API endpoints for streaming canonical storage data."""

import json
from datetime import datetime, timezone
from typing import Annotated, AsyncGenerator, List

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from backend.api.v1.schemas.export import ExportSummary, MemoryTypeExport
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.storage.interface import get_storage_service, StorageError

logger = structlog.get_logger()
router = APIRouter()

# Memory types available for export
MEMORY_TYPES = [
    "people",
    "episodes",
    "relationships",
    "preferences",
    "decisions",
    "knowledge",
    "evidence",
    "claims",
]

# Raw data types available for export
RAW_TYPES = [
    "email",
    "calendar",
    "contact",
]


@router.get("/summary", response_model=ExportSummary)
async def get_export_summary(
    current_user: Annotated[User, Depends(get_current_user)],
) -> ExportSummary:
    """
    Get a summary of records available for export by type.

    Returns counts for each memory type in the user's canonical storage.
    """
    storage = get_storage_service()
    counts = {}

    for memory_type in MEMORY_TYPES:
        try:
            memory_ids = await storage.list_memories(current_user.id, memory_type)
            counts[memory_type] = len(memory_ids)
        except StorageError as e:
            logger.warning(
                "Failed to list memories for type",
                memory_type=memory_type,
                error=str(e),
            )
            counts[memory_type] = 0

    return ExportSummary(**counts)


async def _stream_full_export(
    user_id: str,
    storage,
) -> AsyncGenerator[bytes, None]:
    """Generate streaming JSON for full export."""
    export_time = datetime.now(timezone.utc).isoformat()

    # Start JSON object
    yield b'{\n'
    yield f'  "metadata": {{\n'.encode()
    yield f'    "user_id": "{user_id}",\n'.encode()
    yield f'    "exported_at": "{export_time}",\n'.encode()
    yield f'    "memory_types": {json.dumps(MEMORY_TYPES)},\n'.encode()

    # Calculate total records
    total_records = 0
    memory_data = {}

    for memory_type in MEMORY_TYPES:
        try:
            from uuid import UUID
            memory_ids = await storage.list_memories(UUID(user_id), memory_type)
            memory_data[memory_type] = memory_ids
            total_records += len(memory_ids)
        except StorageError:
            memory_data[memory_type] = []

    yield f'    "total_records": {total_records}\n'.encode()
    yield b'  },\n'
    yield b'  "memories": {\n'

    # Stream each memory type
    type_count = len(MEMORY_TYPES)
    for idx, memory_type in enumerate(MEMORY_TYPES):
        yield f'    "{memory_type}": [\n'.encode()

        memory_ids = memory_data.get(memory_type, [])
        for i, memory_id in enumerate(memory_ids):
            try:
                # Read each memory record using export_user_data pattern
                async for path, content in storage.export_user_data(UUID(user_id)):
                    if f"memories/{memory_type}/{memory_id}" in path:
                        # Parse and re-serialize for consistent formatting
                        record = json.loads(content.decode("utf-8"))
                        record_json = json.dumps(record, indent=6)
                        # Indent properly
                        indented = record_json.replace("\n", "\n      ")
                        yield f"      {indented}".encode()
                        if i < len(memory_ids) - 1:
                            yield b","
                        yield b"\n"
                        break
            except Exception as e:
                logger.warning(
                    "Failed to read memory for export",
                    memory_type=memory_type,
                    memory_id=str(memory_id),
                    error=str(e),
                )

        yield b"    ]"
        if idx < type_count - 1:
            yield b","
        yield b"\n"

    yield b"  }\n"
    yield b"}\n"


async def _stream_full_export_simple(
    user_id: str,
    storage,
) -> AsyncGenerator[bytes, None]:
    """Generate streaming JSON for full export using direct file reads."""
    from uuid import UUID

    export_time = datetime.now(timezone.utc).isoformat()

    # Collect all data first for accurate total count
    all_memories = {}
    total_records = 0

    for memory_type in MEMORY_TYPES:
        try:
            memory_ids = await storage.list_memories(UUID(user_id), memory_type)
            all_memories[memory_type] = memory_ids
            total_records += len(memory_ids)
        except StorageError:
            all_memories[memory_type] = []

    # Start JSON object
    yield b'{\n'
    yield f'  "metadata": {{\n'.encode()
    yield f'    "user_id": "{user_id}",\n'.encode()
    yield f'    "exported_at": "{export_time}",\n'.encode()
    yield f'    "memory_types": {json.dumps(MEMORY_TYPES)},\n'.encode()
    yield f'    "total_records": {total_records}\n'.encode()
    yield b'  },\n'
    yield b'  "memories": {\n'

    # Stream each memory type
    type_count = len(MEMORY_TYPES)
    for idx, memory_type in enumerate(MEMORY_TYPES):
        yield f'    "{memory_type}": [\n'.encode()

        memory_ids = all_memories.get(memory_type, [])
        records_yielded = 0

        for memory_id in memory_ids:
            try:
                # Use export_user_data to get the actual content
                async for path, content in storage.export_user_data(UUID(user_id)):
                    if f"memories/{memory_type}/{memory_id}" in path:
                        record = json.loads(content.decode("utf-8"))
                        record_json = json.dumps(record, indent=6)
                        indented = "      " + record_json.replace("\n", "\n      ")

                        if records_yielded > 0:
                            yield b",\n"
                        yield indented.encode()
                        records_yielded += 1
                        break
            except Exception as e:
                logger.warning(
                    "Failed to read memory for export",
                    memory_type=memory_type,
                    memory_id=str(memory_id),
                    error=str(e),
                )

        if records_yielded > 0:
            yield b"\n"
        yield b"    ]"
        if idx < type_count - 1:
            yield b","
        yield b"\n"

    yield b"  }\n"
    yield b"}\n"


@router.get("/full")
async def export_full(
    current_user: Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    """
    Stream all canonical JSON files for the user.

    Returns a JSON object containing metadata and all memory records
    organized by type. Uses streaming for efficient memory usage.
    """
    storage = get_storage_service()
    user_id = str(current_user.id)
    filename = f"continuum_export_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"

    return StreamingResponse(
        _stream_full_export_simple(user_id, storage),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get("/memories/{memory_type}", response_model=MemoryTypeExport)
async def export_memory_type(
    memory_type: str,
    current_user: Annotated[User, Depends(get_current_user)],
) -> MemoryTypeExport:
    """
    Export all records of a specific memory type.

    Valid memory types: people, episodes, relationships, preferences,
    decisions, knowledge, evidence, claims.
    """
    if memory_type not in MEMORY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid memory type: {memory_type}. Valid types: {', '.join(MEMORY_TYPES)}",
        )

    storage = get_storage_service()
    records = []

    try:
        memory_ids = await storage.list_memories(current_user.id, memory_type)

        for memory_id in memory_ids:
            try:
                async for path, content in storage.export_user_data(current_user.id):
                    if f"memories/{memory_type}/{memory_id}" in path:
                        record = json.loads(content.decode("utf-8"))
                        records.append(record)
                        break
            except Exception as e:
                logger.warning(
                    "Failed to read memory record",
                    memory_type=memory_type,
                    memory_id=str(memory_id),
                    error=str(e),
                )

    except StorageError as e:
        logger.error(
            "Failed to list memories",
            memory_type=memory_type,
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve memory records",
        )

    return MemoryTypeExport(
        type=memory_type,
        count=len(records),
        records=records,
    )


async def _stream_raw_export(
    user_id: str,
    storage,
) -> AsyncGenerator[bytes, None]:
    """Generate streaming JSON for raw data export."""
    from uuid import UUID

    export_time = datetime.now(timezone.utc).isoformat()

    # Start JSON object
    yield b'{\n'
    yield f'  "metadata": {{\n'.encode()
    yield f'    "user_id": "{user_id}",\n'.encode()
    yield f'    "exported_at": "{export_time}",\n'.encode()
    yield f'    "raw_types": {json.dumps(RAW_TYPES)}\n'.encode()
    yield b'  },\n'
    yield b'  "raw_data": {\n'

    # Stream each raw data type
    type_count = len(RAW_TYPES)
    for idx, raw_type in enumerate(RAW_TYPES):
        yield f'    "{raw_type}": [\n'.encode()

        records_yielded = 0
        try:
            async for path, content in storage.export_user_data(UUID(user_id)):
                if f"raw/{raw_type}/" in path:
                    try:
                        record = json.loads(content.decode("utf-8"))
                        record_json = json.dumps(record, indent=6)
                        indented = "      " + record_json.replace("\n", "\n      ")

                        if records_yielded > 0:
                            yield b",\n"
                        yield indented.encode()
                        records_yielded += 1
                    except json.JSONDecodeError:
                        logger.warning(
                            "Failed to parse raw data JSON",
                            path=path,
                        )
        except StorageError as e:
            logger.warning(
                "Failed to export raw data",
                raw_type=raw_type,
                error=str(e),
            )

        if records_yielded > 0:
            yield b"\n"
        yield b"    ]"
        if idx < type_count - 1:
            yield b","
        yield b"\n"

    yield b"  }\n"
    yield b"}\n"


@router.get("/raw")
async def export_raw(
    current_user: Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    """
    Stream all raw synced data (email, calendar, contact).

    Returns a JSON object containing metadata and all raw data records
    organized by type. Uses streaming for efficient memory usage.
    """
    storage = get_storage_service()
    user_id = str(current_user.id)
    filename = f"continuum_raw_export_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"

    return StreamingResponse(
        _stream_raw_export(user_id, storage),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
