"""Evidence and provenance endpoints.

Provides REST API for accessing evidence records that link claims to
source data. Uses MemoryService backed by Supabase Storage.
"""

from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.v1.schemas.common import PaginationMetadata
from backend.api.v1.schemas.evidence import (
    EvidenceLinkResponse,
    EvidenceListResponse,
    EvidenceVerifyRequest,
    EvidenceVerifyResponse,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user, get_memory_service
from backend.memory.schemas.base import create_urn, extract_id_from_urn
from backend.memory.schemas.evidence import EvidenceRecord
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


def _evidence_to_response(
    evidence: EvidenceRecord,
    claim_id: UUID | None = None,
    claim_field: str | None = None,
) -> EvidenceLinkResponse:
    """Convert EvidenceRecord to EvidenceLinkResponse."""
    evidence_uuid = _extract_uuid_from_id(evidence.id)

    return EvidenceLinkResponse(
        id=evidence_uuid,
        claim_type="entity_attribute",
        claim_id=claim_id or evidence_uuid,  # Use evidence ID as claim ID if not provided
        claim_field=claim_field,
        source_artifact_id=evidence_uuid,  # Use evidence ID as artifact reference
        source_artifact_type=evidence.source_type,
        source_artifact_date=evidence.occurred_at,
        extraction_method="direct",  # Default extraction method
        extraction_prompt=None,
        extracted_text=evidence.extracted_text or "",
        confidence_score=0.8,  # Default confidence for direct evidence
        created_at=evidence.created_at,
    )


@router.get("/{evidence_id}", response_model=EvidenceLinkResponse)
async def get_evidence(
    evidence_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
) -> EvidenceLinkResponse:
    """
    Get a specific evidence link.

    Shows exactly what source data supports a specific claim.
    """
    logger.info("get_evidence", user_id=str(current_user.id), evidence_id=str(evidence_id))

    # Build URN for the evidence
    evidence_urn = create_urn("evidence", str(current_user.id), str(evidence_id))

    # Try to get from storage
    evidence = await memory_service.get_evidence(current_user.id, evidence_urn)

    if evidence is None:
        # Also try with raw UUID in case the URN format differs
        evidence = await memory_service.get_evidence(current_user.id, str(evidence_id))

    if evidence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found",
        )

    return _evidence_to_response(evidence)


@router.get("/artifact/{artifact_id}", response_model=EvidenceListResponse)
async def get_evidence_from_artifact(
    artifact_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, alias="page_size", description="Items per page"),
) -> EvidenceListResponse:
    """
    Get all evidence derived from a specific artifact (email, event, etc.).

    Shows what claims were extracted from a single source.
    """
    logger.info("get_evidence_from_artifact", user_id=str(current_user.id), artifact_id=str(artifact_id))

    # Get evidence records for this artifact
    evidence_list = await memory_service.get_evidence_for_artifact(
        current_user.id,
        str(artifact_id),
    )

    # Calculate pagination
    total = len(evidence_list)
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Apply pagination
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_evidence = evidence_list[start_idx:end_idx]

    # Convert to response format
    items = [
        _evidence_to_response(ev, claim_id=artifact_id)
        for ev in paginated_evidence
    ]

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


@router.post("/verifications", response_model=EvidenceVerifyResponse)
async def verify_claim(
    request: EvidenceVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    memory_service: Annotated[MemoryService, Depends(get_memory_service)],
) -> EvidenceVerifyResponse:
    """
    Create a verification for a claim to check if it is supported by evidence.

    This is the core of Continuum's no-hallucination guarantee.
    Given a claim about an entity, this endpoint searches for supporting
    or contradicting evidence.
    """
    # TODO: Implement full claim verification with NLP
    # For now, return not implemented
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Claim verification not yet implemented",
    )
