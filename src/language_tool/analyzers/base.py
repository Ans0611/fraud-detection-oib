"""Abstract base for spell-check analyzers."""

import abc

from language_tool.contracts.extraction import ExtractionResult
from language_tool.contracts.language_scores import SpellCheckerOutputV1


class SpellCheckAnalyzer(abc.ABC):
    """Strategy interface for spell-checking."""

    @abc.abstractmethod
    async def analyze(self, extraction: ExtractionResult) -> SpellCheckerOutputV1:
        """Analyze extracted text and return spell-check output.

        Args:
            extraction: Canonical extraction result containing document text.

        Returns:
            Spell-check output with document_type and spell_score.
        """
        ...
