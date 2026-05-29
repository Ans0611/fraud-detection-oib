"""Pipeline result contract for multi-tool document analysis."""

from pydantic import BaseModel, Field

from language_tool.contracts.language_scores import LanguageScoresV1


class PipelineResult(BaseModel):
    """Collated output from all analysis tools run against a single document.

    Each tool adds an optional result field.  When a tool fails its field
    remains ``None`` and the error is recorded in ``tool_errors``.
    """

    document_type: str = Field(
        default="unknown", description="Inferred document type"
    )
    language: LanguageScoresV1 | None = Field(
        default=None,
        description="Language quality scores (spell + grammar)",
    )
    # Future tool result fields:
    # metadata: MetadataScoresV1 | None = None
    # font: FontScoresV1 | None = None
    # reconciliation: ReconciliationScoresV1 | None = None
    tool_errors: dict[str, str] = Field(
        default_factory=dict,
        description="Map of tool_name to error message for tools that failed",
    )
