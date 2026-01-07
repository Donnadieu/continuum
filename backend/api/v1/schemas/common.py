"""Common response schemas used across API endpoints."""

from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Standardized error response format."""

    error: str = Field(..., description="Error type or code")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional error details or context",
    )


class SuccessResponse(BaseModel):
    """Standardized success response for simple operations."""

    success: bool = Field(default=True, description="Operation success status")
    message: str = Field(..., description="Human-readable success message")
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional additional data",
    )


class DeleteResponse(BaseModel):
    """Standardized response for DELETE operations."""

    success: bool = Field(default=True, description="Deletion success status")
    message: str = Field(..., description="Human-readable confirmation message")
    deleted_id: Optional[UUID] = Field(
        default=None,
        description="ID of the deleted resource",
    )


class PaginationMetadata(BaseModel):
    """Metadata for paginated responses."""

    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_more: bool = Field(..., description="Whether there are more pages")
