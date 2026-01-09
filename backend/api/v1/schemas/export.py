"""Export API response schemas."""

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class ExportSummary(BaseModel):
    """Summary of available records for export."""

    people: int = Field(default=0, description="Number of people records")
    episodes: int = Field(default=0, description="Number of episode records")
    relationships: int = Field(default=0, description="Number of relationship records")
    preferences: int = Field(default=0, description="Number of preference records")
    decisions: int = Field(default=0, description="Number of decision records")
    knowledge: int = Field(default=0, description="Number of knowledge records")
    evidence: int = Field(default=0, description="Number of evidence records")
    claims: int = Field(default=0, description="Number of claim records")


class MemoryTypeExport(BaseModel):
    """Export response for a specific memory type."""

    type: str = Field(..., description="The memory type")
    count: int = Field(..., description="Number of records")
    records: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of memory records",
    )


class ExportMetadata(BaseModel):
    """Metadata included in full export."""

    user_id: str = Field(..., description="User ID for the export")
    exported_at: str = Field(..., description="ISO timestamp of export")
    memory_types: List[str] = Field(..., description="Types included in export")
    total_records: int = Field(..., description="Total number of records")
