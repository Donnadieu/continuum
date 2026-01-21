"""Entity management endpoints.

Provides REST API for managing entities (people, organizations, places)
using MemoryService backed by Supabase Storage.
"""

from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.v1.schemas.common import PaginationMetadata
from backend.api.v1.schemas.entities import (
    EntityAliasResponse,
    EntityListResponse,
    EntityMergeRequest,
    EntityMergeResponse,
    EntityResponse,
    EntityUpdateRequest,
    RelationshipListResponse,
    RelationshipResponse,
)
from backend.api.v1.schemas.evidence import EvidenceLinkResponse, EvidenceListResponse
from backend.db.models.user import User
from backend.dependencies import get_current_user, get_memory_service
from backend.memory.schemas.base import create_urn, extract_id_from_urn
from backend.memory.service import MemoryService

logger = structlog.get_logger()
router = APIRouter()


def _extract_uuid_from_id(id_str: str) -> UUID:
    """Extract UUID from a URN or raw UUID string."""
    result = extract_id_from_urn(id_str)
    if result:
        _, _, record_id = result
        return UUID(record_id)
    return UUID(id_str)


def _person_to_entity_response(
    person,
    relationships: list | None = None,
) -> EntityResponse:
    """Convert PersonRecord to EntityResponse."""
    # Extract UUID from the person URN
    person_uuid = _extract_uuid_from_id(person.id)

    # Build alias responses from the person's aliases and emails
    aliases = []
    for alias in person.aliases:
        aliases.append(
            EntityAliasResponse(
                id=person_uuid,  # Use person's UUID for alias
                alias_type="name",
                alias_value=alias,
                source_artifact_id=None,
            )
        )
    for email in person.emails:
        aliases.append(
            EntityAliasResponse(
                id=person_uuid,
                alias_type="email",
                alias_value=email,
                source_artifact_id=None,
            )
        )
    for phone in person.phones:
        aliases.append(
            EntityAliasResponse(
                id=person_uuid,
                alias_type="phone",
                alias_value=phone,
                source_artifact_id=None,
            )
        )

    # Convert relationships if provided
    relationship_responses = []
    if relationships:
        for rel in relationships:
            rel_uuid = _extract_uuid_from_id(rel.id)
            person_ref_uuid = _extract_uuid_from_id(rel.person_ref.id)
            relationship_responses.append(
                RelationshipResponse(
                    id=rel_uuid,
                    from_entity_id=person_uuid,  # The user (self)
                    to_entity_id=person_ref_uuid,
                    from_entity_name=None,  # User's name not available here
                    to_entity_name=person.canonical_name,
                    relationship_type=rel.relationship_type.value,
                    strength=rel.relationship_strength,
                    confidence_score=rel.confidence,
                    is_inferred=not rel.is_verified,
                    inference_reason=None,
                    valid_from=rel.first_interaction_date,
                    valid_until=None,
                    created_at=rel.created_at,
                    updated_at=rel.updated_at,
                )
            )

    # Build attributes dict from person fields
    attributes = {}
    if person.current_company:
        attributes["current_company"] = person.current_company
    if person.current_title:
        attributes["current_title"] = person.current_title
    if person.source_type and person.source_type != "unknown":
        attributes["source_type"] = person.source_type
    if person.interaction_count > 1:
        attributes["interaction_count"] = person.interaction_count
    if person.first_seen_at:
        attributes["first_seen_at"] = person.first_seen_at.isoformat()
    if person.last_seen_at:
        attributes["last_seen_at"] = person.last_seen_at.isoformat()

    return EntityResponse(
        id=person_uuid,
        entity_type="person",
        canonical_name=person.canonical_name,
        attributes=attributes,
        confidence_score=person.confidence,
        aliases=aliases,
        relationships=relationship_responses,
        created_at=person.created_at,
        updated_at=person.updated_at,
    )


@router.get("", response_model=EntityListResponse)
async def list_entities(
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
    entity_type: str | None = Query(None, description="Filter by type: person, organization, place"),
    search: str | None = Query(None, description="Search by name or alias"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> EntityListResponse:
    """
    List all entities for the current user.

    Entities are people, organizations, and places extracted from the user's
    data sources. Currently only 'person' type is supported.
    """
    logger.info("list_entities", user_id=str(current_user.id), entity_type=entity_type, search=search)

    # Currently only person entities are supported
    if entity_type and entity_type != "person":
        # Return empty list for unsupported entity types
        return EntityListResponse(
            items=[],
            pagination=PaginationMetadata(
                total=0,
                page=page,
                page_size=page_size,
                total_pages=1,
                has_more=False,
            ),
        )

    # Get persons based on search or list all
    if search:
        persons = await memory_service.query_persons_by_name(current_user.id, search)
    else:
        persons = await memory_service.list_persons(current_user.id)

    # Calculate pagination
    total = len(persons)
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Apply pagination
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_persons = persons[start_idx:end_idx]

    # Convert to response format
    items = [
        _person_to_entity_response(person)
        for person in paginated_persons
    ]

    return EntityListResponse(
        items=items,
        pagination=PaginationMetadata(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        ),
    )


@router.get("/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
) -> EntityResponse:
    """
    Get detailed information about a specific entity.

    Includes aliases and relationships.
    """
    logger.info("get_entity", user_id=str(current_user.id), entity_id=str(entity_id))

    # Build URN for the person
    person_urn = create_urn("person", str(current_user.id), str(entity_id))

    # Try to get from storage
    person = await memory_service.get_person(current_user.id, person_urn)

    if person is None:
        # Also try with raw UUID in case the URN format differs
        person = await memory_service.get_person(current_user.id, str(entity_id))

    if person is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity not found",
        )

    # Get relationships for this person
    relationships = await memory_service.get_relationships_for_person(
        current_user.id, person.id
    )

    return _person_to_entity_response(person, relationships)


@router.get("/{entity_id}/evidence", response_model=EvidenceListResponse)
async def get_entity_evidence(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
    claim_field: str | None = Query(None, description="Filter by specific field"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, alias="page_size", description="Items per page"),
) -> EvidenceListResponse:
    """
    Get all evidence supporting claims about an entity.

    This shows exactly why we know what we know about this entity.
    """
    logger.info("get_entity_evidence", user_id=str(current_user.id), entity_id=str(entity_id))

    # Build URN for the person
    person_urn = create_urn("person", str(current_user.id), str(entity_id))

    # Get the person to check evidence refs
    person = await memory_service.get_person(current_user.id, person_urn)
    if person is None:
        person = await memory_service.get_person(current_user.id, str(entity_id))

    if person is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity not found",
        )

    # Get evidence records from person's evidence_refs
    all_evidence_responses = []
    for evidence_ref in person.evidence_refs:
        evidence = await memory_service.get_evidence(current_user.id, evidence_ref.id)
        if evidence:
            evidence_uuid = _extract_uuid_from_id(evidence.id)
            # Create a simplified evidence link response
            # Note: EvidenceRecord doesn't have extraction_method field,
            # so we use default and the ref's confidence if available
            all_evidence_responses.append(
                EvidenceLinkResponse(
                    id=evidence_uuid,
                    claim_type="entity_attribute",
                    claim_id=entity_id,
                    claim_field=claim_field,
                    source_artifact_id=evidence_uuid,  # Use evidence ID as artifact ref
                    source_artifact_type=evidence.source_type,
                    source_artifact_date=evidence.occurred_at,
                    extraction_method="direct",  # Default extraction method
                    extraction_prompt=None,
                    extracted_text=evidence.extracted_text or "",
                    confidence_score=evidence_ref.confidence or 0.5,
                    created_at=evidence.created_at,
                )
            )

    # Calculate pagination
    total = len(all_evidence_responses)
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Apply pagination
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    items = all_evidence_responses[start_idx:end_idx]

    return EvidenceListResponse(
        items=items,
        pagination=PaginationMetadata(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        ),
    )


@router.get("/{entity_id}/relationships", response_model=RelationshipListResponse)
async def get_entity_relationships(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
    relationship_type: str | None = Query(None, description="Filter by type"),
    include_inferred: bool = Query(True, description="Include inferred relationships"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, alias="page_size", description="Items per page"),
) -> RelationshipListResponse:
    """
    Get all relationships for an entity.

    Shows connections to other entities with confidence scores.
    """
    logger.info("get_entity_relationships", user_id=str(current_user.id), entity_id=str(entity_id))

    # Build URN for the person
    person_urn = create_urn("person", str(current_user.id), str(entity_id))

    # Verify entity exists
    person = await memory_service.get_person(current_user.id, person_urn)
    if person is None:
        person = await memory_service.get_person(current_user.id, str(entity_id))

    if person is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity not found",
        )

    # Get relationships for this person
    relationships = await memory_service.get_relationships_for_person(
        current_user.id, person.id
    )

    # Filter by type if specified
    if relationship_type:
        relationships = [
            r for r in relationships
            if r.relationship_type.value == relationship_type
        ]

    # Filter out inferred if not requested
    if not include_inferred:
        relationships = [r for r in relationships if r.is_verified]

    # Convert to response format
    all_responses = []
    for rel in relationships:
        rel_uuid = _extract_uuid_from_id(rel.id)
        person_ref_uuid = _extract_uuid_from_id(rel.person_ref.id)
        all_responses.append(
            RelationshipResponse(
                id=rel_uuid,
                from_entity_id=entity_id,
                to_entity_id=person_ref_uuid,
                from_entity_name=None,
                to_entity_name=person.canonical_name,
                relationship_type=rel.relationship_type.value,
                strength=rel.relationship_strength,
                confidence_score=rel.confidence,
                is_inferred=not rel.is_verified,
                inference_reason=None,
                valid_from=rel.first_interaction_date,
                valid_until=None,
                created_at=rel.created_at,
                updated_at=rel.updated_at,
            )
        )

    # Calculate pagination
    total = len(all_responses)
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Apply pagination
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    items = all_responses[start_idx:end_idx]

    return RelationshipListResponse(
        items=items,
        pagination=PaginationMetadata(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        ),
    )


@router.post("/{entity_id}/merges", response_model=EntityMergeResponse)
async def merge_entities(
    entity_id: UUID,
    merge_request: EntityMergeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
) -> EntityMergeResponse:
    """
    Merge multiple entities into one target entity.

    Use this when multiple entities represent the same real-world person/org.
    Evidence and relationships from source entities are merged into the target.
    Source entities are deleted after the merge.

    Args:
        entity_id: Target entity to merge into
        merge_request: Contains merge_from_ids - list of entity IDs to merge from

    Returns:
        EntityMergeResponse with merged entity, count, and deleted IDs
    """
    logger.info(
        "merge_entities",
        user_id=str(current_user.id),
        target_id=str(entity_id),
        source_ids=[str(id) for id in merge_request.merge_from_ids],
    )

    # Get target entity
    target_urn = create_urn("person", str(current_user.id), str(entity_id))
    target_person = await memory_service.get_person(current_user.id, target_urn)

    if target_person is None:
        target_person = await memory_service.get_person(current_user.id, str(entity_id))

    if target_person is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target entity not found",
        )

    deleted_ids: list[UUID] = []

    # Process each source entity to merge
    for source_id in merge_request.merge_from_ids:
        # Don't allow merging an entity into itself
        if source_id == entity_id:
            continue

        source_urn = create_urn("person", str(current_user.id), str(source_id))
        source_person = await memory_service.get_person(current_user.id, source_urn)

        if source_person is None:
            source_person = await memory_service.get_person(current_user.id, str(source_id))

        if source_person is None:
            logger.warning("Source entity not found, skipping", source_id=str(source_id))
            continue

        # Merge data from source to target
        # 1. Merge aliases (add canonical_name as alias if different)
        if source_person.canonical_name != target_person.canonical_name:
            target_person.add_alias(source_person.canonical_name)
        for alias in source_person.aliases:
            target_person.add_alias(alias)

        # 2. Merge contact information
        for email in source_person.emails:
            target_person.add_email(email)
        for phone in source_person.phones:
            target_person.add_phone(phone)

        # 3. Merge evidence references
        for evidence_ref in source_person.evidence_refs:
            target_person.add_evidence(evidence_ref.id)

        # 4. Merge episode references
        for episode_ref in source_person.episode_refs:
            target_person.add_episode(episode_ref.id, episode_ref.role)

        # 5. Update interaction count
        target_person.interaction_count += source_person.interaction_count

        # 6. Update temporal fields
        if source_person.first_seen_at and (
            target_person.first_seen_at is None
            or source_person.first_seen_at < target_person.first_seen_at
        ):
            target_person.first_seen_at = source_person.first_seen_at

        if source_person.last_seen_at and (
            target_person.last_seen_at is None
            or source_person.last_seen_at > target_person.last_seen_at
        ):
            target_person.last_seen_at = source_person.last_seen_at

        # 7. Record merge provenance
        target_person.merge_from(source_person.id)

        # 8. Update relationships pointing to source entity
        relationships = await memory_service.get_relationships_for_person(
            current_user.id, source_person.id
        )
        for rel in relationships:
            # Update relationship to point to target
            rel.person_ref.id = target_person.id
            await memory_service.save_relationship(current_user.id, rel)

        # 9. Delete source entity
        deleted = await memory_service.delete_person(current_user.id, source_person.id)
        if deleted:
            deleted_ids.append(source_id)
            logger.info("Merged and deleted source entity", source_id=str(source_id))

    # Save the updated target entity
    await memory_service.save_person(current_user.id, target_person)

    # Get updated relationships for response
    relationships = await memory_service.get_relationships_for_person(
        current_user.id, target_person.id
    )

    merged_entity = _person_to_entity_response(target_person, relationships)

    return EntityMergeResponse(
        merged_entity=merged_entity,
        merged_count=len(deleted_ids),
        deleted_ids=deleted_ids,
    )


@router.patch("/{entity_id}", response_model=EntityResponse)
async def update_entity(
    entity_id: UUID,
    update_request: EntityUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
) -> EntityResponse:
    """
    Manually update an entity.

    Use this to correct automatically extracted information.
    Only updates fields that are explicitly provided in the request body.

    Args:
        entity_id: The entity ID to update
        update_request: Partial update with optional name, type, and attributes

    Returns:
        The updated entity
    """
    logger.info(
        "update_entity",
        user_id=str(current_user.id),
        entity_id=str(entity_id),
        fields=list(update_request.model_dump(exclude_unset=True).keys()),
    )

    # Get the entity to verify user owns it
    person_urn = create_urn("person", str(current_user.id), str(entity_id))
    person = await memory_service.get_person(current_user.id, person_urn)

    if person is None:
        # Also try with raw UUID
        person = await memory_service.get_person(current_user.id, str(entity_id))

    if person is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity not found",
        )

    # Apply partial updates - only update fields that were explicitly set
    updates = update_request.model_dump(exclude_unset=True)

    if "canonical_name" in updates and updates["canonical_name"]:
        # Add old canonical name as alias if different
        old_name = person.canonical_name
        if old_name != updates["canonical_name"]:
            # Update canonical name first
            person.canonical_name = updates["canonical_name"]
            # Then add old name as alias (add_alias checks against new canonical_name)
            person.add_alias(old_name)

    if "attributes" in updates and updates["attributes"]:
        attrs = updates["attributes"]
        # Map supported attributes to person fields
        if "current_company" in attrs:
            person.current_company = attrs["current_company"]
        if "current_title" in attrs:
            person.current_title = attrs["current_title"]

    # entity_type updates are not supported for person records (they are always "person")
    if "entity_type" in updates and updates["entity_type"]:
        if updates["entity_type"] != "person":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot change entity type. Only 'person' entities are supported.",
            )

    # Mark as verified since user manually edited
    person.is_verified = True

    # Save the updated entity
    await memory_service.save_person(current_user.id, person)

    # Get relationships for response
    relationships = await memory_service.get_relationships_for_person(
        current_user.id, person.id
    )

    logger.info(
        "entity_updated",
        user_id=str(current_user.id),
        entity_id=str(entity_id),
    )

    return _person_to_entity_response(person, relationships)
