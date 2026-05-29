"""ING-01 extraction contract — request and response models for document ingestion."""

from pydantic import BaseModel, Field


class ExtractionRequest(BaseModel):
    """Request payload for document text extraction."""

    file_content: bytes = Field(
        description="Raw file content", exclude=True, repr=False)
    file_name: str = Field(min_length=1, description="Original file name")
    content_type: str = Field(
        min_length=1, description="MIME content type of the file")


class PageText(BaseModel):
    """Text extracted from a single page."""

    page_number: int = Field(ge=1, description="1-based page number")
    text: str = Field(description="Extracted text for the page")


class ExtractionResult(BaseModel):
    """Canonical extraction output normalised from ADI or other providers."""

    document_type: str = Field(
        default="unknown", description="Inferred document type")
    status: str = Field(
        pattern="^(success|partial|failed)$",
        description="Extraction outcome status",
    )
    full_text: str = Field(description="Concatenated text across all pages")
    pages: list[PageText] = Field(
        default_factory=list, description="Per-page text segments")
    metadata: dict[str, str] = Field(
        default_factory=dict, description="Extraction metadata")
