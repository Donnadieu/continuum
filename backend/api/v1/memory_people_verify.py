"""Memory Dashboard People Verification API endpoint.

Provides endpoint for the memory dashboard UI to:
- Verify and correct person information
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.v1.memory_helpers import (
    PERSON_CHECK_QUERY,
    PERSON_UPDATE_QUERY,
    get_neo4j_service,
    parse_datetime,
    parse_json_field,
)
from backend.api.v1.schemas.memory import (
    PersonDetail,
    PersonVerifyRequest,
    PersonVerifyResponse,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn

logger = structlog.get_logger()
router = APIRouter()


@router.put("/people/{person_id}/verify", response_model=PersonVerifyResponse)
async def verify_person(
    person_id: UUID,
    request: PersonVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
) -> PersonVerifyResponse:
    """
    Verify and optionally correct person information.

    Updates the person's canonical record with corrected information,
    sets is_verified=True, and increments the version number.

    Args:
        person_id: UUID of the person (will be converted to URN internally)
    """
    user_id = str(current_user.id)
    # Convert UUID to URN for internal storage lookup
    person_urn = create_urn("person", user_id, str(person_id))

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Graph database not available",
            )

        # First check the person exists and belongs to this user
        check_results = await neo4j.query(
            PERSON_CHECK_QUERY,
            {"person_id": person_urn, "user_id": user_id},
        )

        if not check_results or not check_results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Person not found",
            )

        existing_person = check_results[0].get("person", {})
        current_version = existing_person.get("version", 1) or 1

        # Build update properties
        update_props = {
            "is_verified": True,
            "version": current_version + 1,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Only update fields that are provided in the request
        if request.name is not None:
            update_props["canonical_name"] = request.name
        if request.email is not None:
            update_props["email"] = request.email
        if request.company is not None:
            update_props["company"] = request.company
        if request.title is not None:
            update_props["title"] = request.title
        if request.phone is not None:
            update_props["phone"] = request.phone
        if request.location is not None:
            update_props["location"] = request.location
        if request.notes is not None:
            update_props["notes"] = request.notes
        if request.relationship_type is not None:
            update_props["relationship_type"] = request.relationship_type

        # Update the person node
        update_results = await neo4j.query(
            PERSON_UPDATE_QUERY,
            {
                "person_id": person_urn,
                "user_id": user_id,
                "update_props": update_props,
            },
        )

        if not update_results or not update_results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update person",
            )

        updated_person = update_results[0].get("person", {})

        # Parse fields
        aliases = parse_json_field(updated_person.get("aliases", []))
        tags = parse_json_field(updated_person.get("tags", []))
        created_at = parse_datetime(updated_person.get("created_at"))
        updated_at = parse_datetime(updated_person.get("updated_at")) or datetime.utcnow()

        await neo4j.close()

        person_detail = PersonDetail(
            id=str(person_id),
            name=updated_person.get("canonical_name", "Unknown"),
            email=updated_person.get("email"),
            company=updated_person.get("company"),
            title=updated_person.get("title"),
            phone=updated_person.get("phone"),
            location=updated_person.get("location"),
            notes=updated_person.get("notes"),
            aliases=aliases if isinstance(aliases, list) else [],
            tags=tags if isinstance(tags, list) else [],
            relationship_type=updated_person.get("relationship_type"),
            last_interaction=None,  # Would need another query
            confidence=updated_person.get("confidence", 0.5) or 0.5,
            is_verified=True,
            episode_count=0,  # Would need another query
            recent_episodes=[],
            created_at=created_at,
            updated_at=updated_at,
            version=updated_person.get("version", current_version + 1),
        )

        return PersonVerifyResponse(
            success=True,
            person=person_detail,
            message="Person verified successfully",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to verify person", error=str(e), person_id=str(person_id), user_id=user_id)
        await neo4j.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify person",
        )
