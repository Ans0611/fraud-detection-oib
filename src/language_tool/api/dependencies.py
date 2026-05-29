"""FastAPI dependency injection providers."""

import hmac
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request

from language_tool.config import LanguageToolConfig
from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter


def _find_dotenv() -> Path | None:
    """Walk up from this file to locate the nearest .env file."""
    current = Path(__file__).resolve().parent
    for parent in (current, *current.parents):
        candidate = parent / ".env"
        if candidate.is_file():
            return candidate
    return None


_env_path = _find_dotenv()
if _env_path:
    load_dotenv(_env_path)


logger = logging.getLogger(__name__)


def get_config() -> LanguageToolConfig:
    """Build configuration from environment variables.

    Returns:
        Populated configuration instance.

    Raises:
        KeyError: When a required environment variable is missing.
    """
    return LanguageToolConfig(
        llm_endpoint=os.environ.get("LLM_BASE_URL", ""),
        llm_key=os.environ["LLM_API_KEY"],
        llm_model=os.environ.get("LLM_MODEL", "gemini-2.5-pro"),
        spell_check_mode=os.environ.get("LANGUAGE_TOOL_SPELL_CHECK_MODE", "auto"),
    )


def verify_api_key(x_api_key: str = Header(...)) -> str:
    """Validate the caller-supplied API key against the expected value.

    Args:
        x_api_key: API key from the ``X-API-Key`` request header.

    Returns:
        The validated API key.

    Raises:
        HTTPException: 401 when the key is missing or invalid.
    """
    expected = os.environ.get("LANGUAGE_TOOL_API_KEY")
    if not expected or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=401, detail="Invalid or missing API key")
    return x_api_key


def get_orchestration_adapter(
    request: Request,
) -> ApiOrchestrationAdapter:
    """Return the app-scoped singleton adapter created during startup.

    Args:
        request: Incoming FastAPI request (provides access to ``app.state``).

    Returns:
        The singleton orchestration adapter.
    """
    return request.app.state.adapter
