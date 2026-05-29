"""Pydantic response models for PDF metadata fraud analysis."""

from pydantic import BaseModel, Field


class RevisionInfo(BaseModel):
    """Metadata snapshot for a single PDF revision."""

    revision_number: int
    author: str | None = None
    creator: str | None = None
    producer: str | None = None
    creation_date: str | None = None
    mod_date: str | None = None


class MetadataFields(BaseModel):
    """Extracted PDF metadata fields with optional revision history."""

    author: str | None = None
    creator: str | None = None
    producer: str | None = None
    creation_date: str | None = None
    mod_date: str | None = None
    revisions: list[RevisionInfo] = Field(default_factory=list)


class MetadataAnalysisResponse(BaseModel):
    """Final analysis result returned by the metadata fraud scorer."""

    score: float = Field(ge=0.0, le=1.0)
    metadata_fields: MetadataFields
    reasoning: str
