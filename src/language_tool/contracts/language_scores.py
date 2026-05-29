"""Versioned Pydantic contracts for language quality scoring output."""

from typing import List, Literal

from pydantic import BaseModel, Field


class SpellCheckerOutputV1(BaseModel):
    """Spell-check analyzer output."""

    document_type: str = Field(
        default="unknown", description="Inferred document type")
    spell_score: float = Field(
        ge=0, le=1, description="Spell score (0 = worst, 1 = perfect)")
    spell_findings: List[str] = Field(
        default_factory=list,
        description="List of spelling errors found (e.g. 'sergent -> sergeant')")


class GrammarOutputV1(BaseModel):
    """Grammar/coherence analyzer output."""

    document_type: str = Field(
        default="unknown", description="Inferred document type")
    grammar_score: float = Field(
        ge=0, le=1, description="Grammar score (0 = worst, 1 = perfect)")


class LanguageScoresV1(BaseModel):
    """Merged language quality scores — the canonical contract for workflow and API handoff."""

    schema_version: Literal["1.0.0"] = "1.0.0"
    document_type: str = Field(
        default="unknown", description="Inferred document type")
    spell_score: float = Field(
        ge=0, le=1, description="Spell score (0 = worst, 1 = perfect)")
    grammar_score: float = Field(
        ge=0, le=1, description="Grammar score (0 = worst, 1 = perfect)")
    final_language_quality_score: float = Field(
        ge=0, le=1, description="Composite language quality score (0 = worst, 1 = perfect)"
    )
    reasoning: List[str] = Field(
        min_length=1, description="Evidence list supporting the scores"
    )
    risk: Literal["low", "medium", "high"] = Field(
        description="Risk level: high, medium, or low")
    risk_reason: str = Field(
        description="Explanation for the risk level")
