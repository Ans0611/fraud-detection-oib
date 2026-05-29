"""Config loader for spacing fraud detection."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

from .models import AppConfig, LLMConfig, ScoringConfig

_CONFIG_PATH = Path(__file__).parent / "config.yml"

_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


@lru_cache(maxsize=1)
def load_config(path: str | Path | None = None) -> AppConfig:
    """Load config, pulling LLM credentials from env rather than YAML."""
    load_dotenv(_ENV_PATH)
    cfg_path = Path(path) if path else _CONFIG_PATH
    with open(cfg_path) as f:
        raw = yaml.safe_load(f) or {}

    scoring_raw = raw.get("scoring", {})
    scoring = ScoringConfig.model_validate(scoring_raw)

    llm = LLMConfig(
        model=os.getenv("LLM_MODEL", "gemini-2.5-pro"),
        base_url=os.getenv("LLM_BASE_URL", ""),
        api_key=os.getenv("LLM_API_KEY", ""),
        temperature=_env_float("SPACING_LLM_TEMPERATURE", 0.1),
        max_tokens=_env_int("SPACING_LLM_MAX_TOKENS", 4096),
    )

    return AppConfig(llm=llm, scoring=scoring)
