"""Runtime configuration for the font_analysis CLI bootstrap."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


DEFAULT_STYLE_SIMILARITY_MIN = 0.8
DEFAULT_SIZE_DELTA_PT = 0.5
DEFAULT_COLOR_DELTA_E2000 = 5.0
DEFAULT_KERNING_ZSCORE = 2.5
DEFAULT_SPARSE_CATEGORY_MIN_TOKENS = 5
DEFAULT_CATEGORY_RELIABILITY_MIN_REGIONS = 2
DEFAULT_PAGE_RISK_HIGH = 0.75
DEFAULT_PAGE_RISK_MEDIUM = 0.4
DEFAULT_LLM_VISION_MODEL = "gemini-2.5-pro"
DEFAULT_LLM_VISION_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

# Default font family aliases to normalize font family jitter.
# Maps variant names (case-insensitive) to a canonical name.
DEFAULT_FONT_FAMILY_ALIASES: dict[str, str] = {
    "Helvetica": "Arial",
    "Helvetica Neue": "Arial",
    "ArialMT": "Arial",
    "Arial MT": "Arial",
    "Tahoma": "Arial",
    "Verdana": "Arial",
    "Times": "Times New Roman",
    "TimesNewRoman": "Times New Roman",
    "TimesNewRomanPSMT": "Times New Roman",
    "Courier": "Courier New",
    "CourierNewPSMT": "Courier New",
    "Calibri Light": "Calibri",
    "Cambria Math": "Cambria",
}

# Generic CSS family keywords stripped from ADI font stacks.
GENERIC_CSS_FAMILIES = frozenset({"sans-serif", "serif", "monospace", "cursive", "fantasy"})


@dataclass(slots=True)
class ThresholdConfig:
    """Static defaults plus per-run overrides for v1 scoring thresholds."""

    style_similarity_min: float = DEFAULT_STYLE_SIMILARITY_MIN
    size_delta_pt: float = DEFAULT_SIZE_DELTA_PT
    color_delta_e2000: float = DEFAULT_COLOR_DELTA_E2000
    kerning_zscore: float = DEFAULT_KERNING_ZSCORE
    sparse_category_min_tokens: int = DEFAULT_SPARSE_CATEGORY_MIN_TOKENS
    category_reliability_min_regions: int = DEFAULT_CATEGORY_RELIABILITY_MIN_REGIONS
    page_risk_high: float = DEFAULT_PAGE_RISK_HIGH
    page_risk_medium: float = DEFAULT_PAGE_RISK_MEDIUM


@dataclass(slots=True)
class LLMVisionConfig:
    """LLM vision runtime settings (replaces Azure Document Intelligence)."""

    api_key: str | None = None
    base_url: str = DEFAULT_LLM_VISION_BASE_URL
    model: str = DEFAULT_LLM_VISION_MODEL
    font_family_aliases: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_FONT_FAMILY_ALIASES))

    def is_configured(self) -> bool:
        """Return True when the API key is present."""
        return bool(self.api_key)


@dataclass(slots=True)
class BaselinePolicy:
    """Role-aware baseline behavior for sparse or weak categories."""

    allow_sparse_category_fallback: bool = True
    allow_document_type_priors: bool = True
    persisted_threshold_profiles_enabled: bool = False


@dataclass(slots=True)
class RuntimeConfig:
    """Top-level runtime configuration for one CLI invocation."""

    thresholds: ThresholdConfig
    llm_vision: LLMVisionConfig
    baseline_policy: BaselinePolicy
    document_type: str | None = None


def load_runtime_config(
    *,
    style_similarity_min: float | None = None,
    size_delta_pt: float | None = None,
    color_delta_e2000: float | None = None,
    kerning_zscore: float | None = None,
    llm_api_key: str | None = None,
    llm_base_url: str | None = None,
    llm_model: str | None = None,
    document_type: str | None = None,
) -> RuntimeConfig:
    """Load runtime config using static defaults plus per-run overrides only."""

    thresholds = ThresholdConfig(
        style_similarity_min=_float_override(style_similarity_min, "FONT_ANALYSIS_STYLE_SIMILARITY_MIN", DEFAULT_STYLE_SIMILARITY_MIN),
        size_delta_pt=_float_override(size_delta_pt, "FONT_ANALYSIS_SIZE_DELTA_PT", DEFAULT_SIZE_DELTA_PT),
        color_delta_e2000=_float_override(color_delta_e2000, "FONT_ANALYSIS_COLOR_DELTA_E2000", DEFAULT_COLOR_DELTA_E2000),
        kerning_zscore=_float_override(kerning_zscore, "FONT_ANALYSIS_KERNING_ZSCORE", DEFAULT_KERNING_ZSCORE),
        sparse_category_min_tokens=_int_env("FONT_ANALYSIS_SPARSE_CATEGORY_MIN_TOKENS", DEFAULT_SPARSE_CATEGORY_MIN_TOKENS),
        category_reliability_min_regions=_int_env("FONT_ANALYSIS_CATEGORY_RELIABILITY_MIN_REGIONS", DEFAULT_CATEGORY_RELIABILITY_MIN_REGIONS),
        page_risk_high=_float_env("FONT_ANALYSIS_PAGE_RISK_HIGH", DEFAULT_PAGE_RISK_HIGH),
        page_risk_medium=_float_env("FONT_ANALYSIS_PAGE_RISK_MEDIUM", DEFAULT_PAGE_RISK_MEDIUM),
    )

    llm_vision = LLMVisionConfig(
        api_key=llm_api_key or os.getenv("LLM_API_KEY"),
        base_url=llm_base_url or os.getenv("LLM_BASE_URL") or DEFAULT_LLM_VISION_BASE_URL,
        model=llm_model or os.getenv("LLM_MODEL") or DEFAULT_LLM_VISION_MODEL,
    )

    return RuntimeConfig(
        thresholds=thresholds,
        llm_vision=llm_vision,
        baseline_policy=BaselinePolicy(),
        document_type=document_type or os.getenv("FONT_ANALYSIS_DOCUMENT_TYPE"),
    )


def _float_override(explicit: float | None, env_key: str, default: float) -> float:
    if explicit is not None:
        return explicit
    return _float_env(env_key, default)


def _float_env(env_key: str, default: float) -> float:
    value = os.getenv(env_key)
    if value is None:
        return default
    return float(value)


def _int_env(env_key: str, default: int) -> int:
    value = os.getenv(env_key)
    if value is None:
        return default
    return int(value)


