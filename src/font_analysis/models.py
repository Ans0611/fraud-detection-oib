"""Typed contracts for the font_analysis CLI bootstrap."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any


class PageType(StrEnum):
    """Supported page content modes."""

    TEXT_BASED = "text-based"
    IMAGE_BASED = "image-based"
    MIXED = "mixed"


class PageModeHint(StrEnum):
    """CLI-level page mode hints for bootstrap behavior."""

    AUTO = "auto"
    TEXT_BASED = "text-based"
    IMAGE_BASED = "image-based"
    MIXED = "mixed"


class RegionRole(StrEnum):
    """Normalized region roles used by later scoring phases."""

    HEADER = "header"
    LOGO = "logo"
    TABLE = "table"
    PARAGRAPH = "paragraph"
    FOOTER = "footer"
    CAPTION = "caption"
    FORM_LABEL = "form_label"
    FORM_VALUE = "form_value"
    LIST_ITEM = "list_item"
    UNKNOWN = "unknown"


class ExtractionSource(StrEnum):
    """Extraction backends supported by the normalized schema."""

    PDFPLUMBER = "pdfplumber"
    AZURE_DI = "azure_di"
    PIPELINE = "pipeline"


class RiskLevel(StrEnum):
    """Coarse-grained risk level for CLI output."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class BoundingBox:
    """Bounding box expressed in points."""

    x: float
    y: float
    width: float
    height: float


@dataclass(slots=True)
class FontMetadata:
    """Font metadata for word or character content."""

    name: str | None = None
    size_pt: float | None = None
    is_bold: bool | None = None
    is_italic: bool | None = None
    is_monospaced: bool | None = None
    color_rgb: tuple[int, int, int] | None = None


@dataclass(slots=True)
class CharacterToken:
    """Optional character-level metadata for native-text pages."""

    character: str
    bbox: BoundingBox | None = None
    font: FontMetadata | None = None
    extraction_source: ExtractionSource = ExtractionSource.PDFPLUMBER


@dataclass(slots=True)
class WordToken:
    """Word-first normalized token model with optional character data."""

    text: str
    bbox: BoundingBox | None = None
    confidence: float | None = None
    font: FontMetadata | None = None
    region_role: RegionRole = RegionRole.UNKNOWN
    role_confidence: float = 0.0
    extraction_source: ExtractionSource = ExtractionSource.PIPELINE
    grouping_key: str | None = None
    baseline_key: str | None = None
    characters: list[CharacterToken] = field(default_factory=list)


@dataclass(slots=True)
class LineRecord:
    """Normalized line containing one or more words."""

    words: list[WordToken] = field(default_factory=list)
    bbox: BoundingBox | None = None
    region_role: RegionRole = RegionRole.UNKNOWN
    role_confidence: float = 0.0


@dataclass(slots=True)
class RegionRecord:
    """Role-aware region for headers, tables, paragraphs, and related groups."""

    region_id: str
    region_role: RegionRole = RegionRole.UNKNOWN
    role_confidence: float = 0.0
    bbox: BoundingBox | None = None
    lines: list[LineRecord] = field(default_factory=list)


@dataclass(slots=True)
class PageRecord:
    """Unified page contract for text-based, image-based, or mixed content."""

    page_number: int
    page_type: PageType
    width_pt: float | None = None
    height_pt: float | None = None
    supports_character_metadata: bool = False
    supports_kerning_analysis: bool = False
    regions: list[RegionRecord] = field(default_factory=list)


@dataclass(slots=True)
class DocumentRequest:
    """Input request for a scoring run."""

    pdf_path: Path
    page_mode_hint: PageModeHint = PageModeHint.AUTO
    document_type: str | None = None


@dataclass(slots=True)
class Finding:
    """Individual anomaly or informational finding."""

    code: str
    message: str
    severity: str = "info"
    page_number: int | None = None
    region_role: RegionRole | None = None
    word_bbox: BoundingBox | None = None


@dataclass(slots=True)
class PageContribution:
    """Page-level output placeholder for later scoring phases."""

    page_number: int
    page_type: PageType | None = None
    score: float = 0.0
    findings: list[Finding] = field(default_factory=list)


@dataclass(slots=True)
class ExtractionMetadata:
    """Metadata describing extraction decisions and runtime policy."""

    extractor_decision: str
    native_text_extractor: str
    raster_extractor: str
    raster_failure_policy: str
    threshold_profile_policy: str
    llm_timeout_seconds: int
    llm_max_retries: int
    page_mode_hint: PageModeHint
    supports_text_pages: bool = True
    supports_image_pages: bool = True
    supports_mixed_pages: bool = True


@dataclass(slots=True)
class ScoreResponse:
    """Structured CLI response for a scoring request."""

    source_file: str
    score: float
    risk_level: RiskLevel
    reasoning: list[str]
    extraction: ExtractionMetadata
    page_contributions: list[PageContribution] = field(default_factory=list)
    normalized_pages: list[PageRecord] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    annotated_output: str | None = None


@dataclass(slots=True)
class ErrorPayload:
    """Structured error payload emitted on CLI failures."""

    error_code: str
    message: str
    exit_code: int
    source_file: str | None = None
    fail_closed: bool = False
    details: dict[str, Any] = field(default_factory=dict)


def _to_primitive(value: Any) -> Any:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, tuple):
        return [_to_primitive(item) for item in value]
    if isinstance(value, list):
        return [_to_primitive(item) for item in value]
    if isinstance(value, dict):
        return {key: _to_primitive(item) for key, item in value.items()}
    if is_dataclass(value):
        return {field_info.name: _to_primitive(getattr(value, field_info.name)) for field_info in fields(value)}
    return value


def to_dict(model: Any) -> dict[str, Any]:
    """Convert a dataclass model into JSON-serializable primitives."""

    return _to_primitive(model)
