"""Application configuration model."""

from typing import Literal

from pydantic import BaseModel, Field


class LanguageToolConfig(BaseModel):
    """Runtime configuration for the language tool pipeline."""

    llm_endpoint: str = Field(
        default="",
        description="LLM API base URL (e.g. Gemini OpenAI-compat or OpenAI endpoint)",
    )
    llm_key: str = Field(description="LLM API key")
    llm_model: str = Field(
        default="gemini-2.5-pro",
        description="Model name (e.g. gemini-2.5-pro or gpt-4.1)",
    )
    spell_check_mode: Literal["auto", "llm"] = Field(
        default="auto", description="Spell-check routing strategy"
    )
    languages: list[str] = Field(
        default=["en"], description="Supported language codes for analysis"
    )
