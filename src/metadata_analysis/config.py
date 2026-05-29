"""Configurable weights and suspicious-tools deny list for metadata analysis."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

_DEFAULTS_PATH = Path(__file__).parent / "metadata_config.toml"

with _DEFAULTS_PATH.open("rb") as _f:
    _DEFAULTS = tomllib.load(_f)


@dataclass
class AnalysisConfig:
    """Runtime configuration for the metadata fraud scorer."""

    suspicious_tools: list[str] = field(
        default_factory=lambda: list(_DEFAULTS["suspicious_tools"]["list"])
    )
    weights: dict[str, int] = field(
        default_factory=lambda: dict(_DEFAULTS["weights"])
    )


def default_config() -> AnalysisConfig:
    """Return an AnalysisConfig with default weights and deny list."""
    return AnalysisConfig()
