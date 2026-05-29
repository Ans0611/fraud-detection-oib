"""Pydantic models for spacing fraud detection pipeline."""

from __future__ import annotations

from typing import Optional

from pathlib import Path

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Config models (mirror config.yml)
# ---------------------------------------------------------------------------

class LLMConfig(BaseModel):
    deployment_name: str = "gpt-4.1"
    api_version: str = ""
    azure_endpoint: str = ""
    api_key: str = ""
    temperature: float = 0.1
    max_tokens: int = 4096


class ScoringConfig(BaseModel):
    severity_max: int = 10
    amplification_exponent: float = 0.5
    signal_weights: dict[str, float] = Field(default_factory=dict)


class AppConfig(BaseModel):
    llm: LLMConfig = LLMConfig()
    scoring: ScoringConfig = ScoringConfig()


# ---------------------------------------------------------------------------
# LLM signal extraction models
# ---------------------------------------------------------------------------

class PositionDetail(BaseModel):
    """Pinpoints a single spacing irregularity."""
    where: str = Field(default="", description="Precise location, e.g. 'between words Total and Amount on line 3'")
    expected: str = Field(default="", description="What normal spacing would look like")
    observed: str = Field(default="", description="What was actually observed")


class SpacingSignal(BaseModel):
    """A single spacing anomaly signal returned by the LLM."""
    severity: int = Field(ge=0, le=10, description="Anomaly severity from 0 (none) to 10 (extreme)")
    evidence: str = Field(default="", description="Brief description of the observed anomaly")
    locations: list[str] = Field(default_factory=list, description="Approximate regions in the document")
    position_details: list[PositionDetail] = Field(default_factory=list, description="Exact positions of each irregularity")
    reasoning: str = Field(default="", description="Forensic reasoning for the severity judgement")


class LLMExtractionResult(BaseModel):
    """Structured output from the LLM spacing analysis."""
    signals: dict[str, SpacingSignal]
    summary: str = ""
    raw_response: Optional[str] = Field(default=None, exclude=True)


# ---------------------------------------------------------------------------
# Scoring models
# ---------------------------------------------------------------------------

class ScoringResult(BaseModel):
    """Output of the fraud scorer."""
    fraud_score: float = Field(ge=0.0, le=1.0)
    signal_contributions: dict[str, float]
    top_signals: list[tuple[str, float]]


# ---------------------------------------------------------------------------
# Final analysis result
# ---------------------------------------------------------------------------

class AnalysisResult(BaseModel):
    """Complete analysis result for a single document image."""
    image: str
    signals: dict[str, SpacingSignal]
    summary: str
    scoring: ScoringResult
    result_file: Optional[str] = Field(default=None, description="Versioned result filename")

    def to_report_dict(self) -> dict:
        """Return a human-friendly dict ready for JSON serialization."""
        return {
            "image": Path(self.image).name,
            "fraud_score": round(self.scoring.fraud_score, 4),
            "summary": self.summary,
            "signals": {
                name: {
                    "severity": sig.severity,
                    "evidence": sig.evidence,
                    "locations": sig.locations,
                    "position_details": [pd.model_dump() for pd in sig.position_details],
                    "reasoning": sig.reasoning,
                    "score_contribution": self.scoring.signal_contributions.get(name, 0),
                }
                for name, sig in self.signals.items()
            },
        }
