"""Language Tool contracts — shared Pydantic models for API and workflow handoff."""

from language_tool.contracts.extraction import (
    ExtractionRequest,
    ExtractionResult,
    PageText,
)
from language_tool.contracts.language_scores import (
    GrammarOutputV1,
    LanguageScoresV1,
    SpellCheckerOutputV1,
)
from language_tool.contracts.errors import ErrorDetail, ErrorResponse
from language_tool.contracts.pipeline import PipelineResult

__all__ = [
    "ErrorDetail",
    "ErrorResponse",
    "ExtractionRequest",
    "ExtractionResult",
    "GrammarOutputV1",
    "LanguageScoresV1",
    "PageText",
    "PipelineResult",
    "SpellCheckerOutputV1",
]
