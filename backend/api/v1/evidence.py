"""Evidence and provenance endpoints."""

from typing import Annotated, List
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.v1.schemas.evidence import (
    EvidenceLinkResponse,
    EvidenceVerifyRequest,
    EvidenceVerifyResponse,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


@router.get("/{evidence_id}", response_model=EvidenceLinkResponse)
async def get_evidence(
    evidence_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> EvidenceLinkResponse:
    """
    Get a specific evidence link.

    Shows exactly what source data supports a specific claim.
    """
    # TODO: Implement evidence retrieval
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Evidence not found",
    )


@router.get("/artifact/{artifact_id}", response_model=List[EvidenceLinkResponse])
async def get_evidence_from_artifact(
    artifact_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> List[EvidenceLinkResponse]:
    """
    Get all evidence derived from a specific artifact (email, event, etc.).

    Shows what claims were extracted from a single source.
    """
    # TODO: Implement artifact evidence lookup
    return []


@router.post("/verifications", response_model=EvidenceVerifyResponse)
async def verify_claim(
    request: EvidenceVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> EvidenceVerifyResponse:
    """
    Create a verification for a claim to check if it is supported by evidence.

    This is the core of Continuum's no-hallucination guarantee.
    Given a claim about an entity, this endpoint searches for supporting
    or contradicting evidence.
    """
    # TODO: Implement claim verification
    # 1. Parse the claim
    # 2. Identify relevant entities
    # 3. Search evidence_links for supporting/contradicting evidence
    # 4. Calculate overall confidence
    # 5. Return verification result
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Claim verification not yet implemented",
    )
