"""Routing policy that selects the appropriate spell-check analyzer."""

import logging

from openai import AsyncOpenAI

from language_tool.analyzers.base import SpellCheckAnalyzer
from language_tool.analyzers.llm_spell_check import LlmSpellCheckAnalyzer
from language_tool.config import LanguageToolConfig

logger = logging.getLogger(__name__)


class SpellCheckRouter:
    """Routes to the correct spell-check analyzer based on configuration.

    Routing rules:
        - ``"llm"``  → LLM-based analyzer via Foundry / OpenAI endpoint.
        - ``"auto"`` → LLM-based analyzer (default production path for English).
    """

    def __init__(
        self,
        config: LanguageToolConfig,
        *,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._config = config
        self._client = client

    def get_analyzer(self) -> SpellCheckAnalyzer:
        """Return the spell-check analyzer matching the configured mode.

        Returns:
            A concrete SpellCheckAnalyzer instance.
        """
        logger.info("SpellCheckRouter: selected LLM analyzer (mode=%s)",
                    self._config.spell_check_mode)
        return LlmSpellCheckAnalyzer(
            endpoint=self._config.llm_endpoint,
            key=self._config.llm_key,
            model=self._config.llm_model,
            client=self._client,
        )
