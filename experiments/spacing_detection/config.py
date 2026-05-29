"""YAML-based config loader for spacing fraud detection."""

from functools import lru_cache
from pathlib import Path

import yaml

from .models import AppConfig

_CONFIG_PATH = Path(__file__).parent / "config.yml"


@lru_cache(maxsize=1)
def load_config(path: str | Path | None = None) -> AppConfig:
    """Load and validate config from YAML, returning a typed AppConfig."""
    cfg_path = Path(path) if path else _CONFIG_PATH
    with open(cfg_path) as f:
        raw = yaml.safe_load(f)
    return AppConfig.model_validate(raw)
