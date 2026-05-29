"""Pipeline orchestrator — dispatches raw file to each tool module in parallel."""

import logging
import time

from language_tool.adapters.adi_adapter import infer_document_type
from language_tool.config import LanguageToolConfig
from language_tool.contracts.extraction import ExtractionRequest
from language_tool.contracts.pipeline import PipelineResult
from language_tool.orchestration.core import LanguageOrchestrator

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    """Dispatches the raw uploaded file to each tool module in parallel.

    Each tool module receives the raw ``ExtractionRequest`` and is
    responsible for its own extraction (ADI, pymupdf, etc.).
    Individual tool failures are captured without aborting the pipeline.

    Args:
        config: Runtime configuration for the language tool pipeline.
    """

    def __init__(self, config: LanguageToolConfig) -> None:
        self._language = LanguageOrchestrator(config)

    async def close(self) -> None:
        """Release all client connection pools."""
        await self._language.close()

    async def execute(self, request: ExtractionRequest) -> PipelineResult:
        """Run all tool modules against the uploaded file in parallel.

        Args:
            request: Raw file wrapped in an extraction request.

        Returns:
            Collated pipeline result from all tools.
        """
        start = time.monotonic()
        logger.info("Pipeline started for file_name=%s", request.file_name)

        document_type = infer_document_type(request.file_name)
        tool_errors: dict[str, str] = {}

        # Run the language tool (add more tools to asyncio.gather when ready).
        language_result = None
        try:
            language_result = await self._language.run(request)
        except Exception as exc:
            logger.error("Language tool failed: %s", exc)
            tool_errors["language"] = str(exc)

        elapsed = time.monotonic() - start
        logger.info(
            "Pipeline complete for file_name=%s — document_type=%s, duration=%.3fs",
            request.file_name,
            document_type,
            elapsed,
        )

        return PipelineResult(
            document_type=document_type,
            language=language_result,
            tool_errors=tool_errors,
        )
