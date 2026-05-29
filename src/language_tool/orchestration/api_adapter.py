"""ORCH-03 — API-callable entrypoint with request validation and error mapping."""

import logging

from language_tool.config import LanguageToolConfig
from language_tool.contracts.errors import ApiValidationError, ErrorDetail, ErrorResponse
from language_tool.contracts.extraction import ExtractionRequest
from language_tool.contracts.pipeline import PipelineResult
from language_tool.orchestration.pipeline import PipelineOrchestrator

logger = logging.getLogger(__name__)

_ALLOWED_CONTENT_TYPES = frozenset({
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/bmp",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
})

_MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


class ApiOrchestrationAdapter:
    """API-facing adapter that validates inputs and delegates to the pipeline orchestrator.

    Args:
        config: Runtime configuration for the language tool pipeline.
    """

    def __init__(self, config: LanguageToolConfig) -> None:
        self._pipeline = PipelineOrchestrator(config)

    async def close(self) -> None:
        """Shut down the underlying pipeline and all its clients."""
        await self._pipeline.close()

    async def process(
        self,
        file_content: bytes,
        file_name: str,
        content_type: str,
    ) -> PipelineResult:
        """Validate the request, execute the pipeline, and return collated results.

        Args:
            file_content: Raw file bytes.
            file_name: Original file name.
            content_type: MIME content type of the file.

        Returns:
            Collated pipeline result from all analysis tools.

        Raises:
            ApiValidationError: On validation failure.
        """
        _validate_request(file_content, content_type)

        request = ExtractionRequest(
            file_content=file_content,
            file_name=file_name,
            content_type=content_type,
        )

        logger.info(
            "API adapter processing file_name=%s",
            file_name,
        )

        try:
            return await self._pipeline.execute(request)
        except ApiValidationError:
            raise
        except Exception as exc:
            logger.error(
                "API adapter unexpected error for file_name=%s: %s",
                file_name,
                exc,
            )
            raise ApiValidationError(
                ErrorResponse(
                    error=ErrorDetail(
                        code="INTERNAL_ERROR",
                        message=f"Unexpected error: {exc}",
                        target="api_adapter.process",
                    ),
                )
            ) from exc


def _validate_request(
    file_content: bytes, content_type: str
) -> None:
    """Validate incoming API request parameters.

    Raises:
        ApiValidationError: When any validation check fails.
    """
    if not file_content:
        raise ApiValidationError(
            ErrorResponse(
                error=ErrorDetail(
                    code="EMPTY_CONTENT",
                    message="file_content must not be empty",
                    target="api_adapter.process",
                ),
            )
        )

    if len(file_content) > _MAX_FILE_SIZE_BYTES:
        raise ApiValidationError(
            ErrorResponse(
                error=ErrorDetail(
                    code="FILE_TOO_LARGE",
                    message=(
                        f"File size {len(file_content)} bytes exceeds the "
                        f"{_MAX_FILE_SIZE_BYTES} byte limit"
                    ),
                    target="api_adapter.process",
                ),
            )
        )

    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise ApiValidationError(
            ErrorResponse(
                error=ErrorDetail(
                    code="UNSUPPORTED_CONTENT_TYPE",
                    message=(
                        f"content_type '{content_type}' is not supported. "
                        f"Allowed: {', '.join(sorted(_ALLOWED_CONTENT_TYPES))}"
                    ),
                    target="api_adapter.process",
                ),
            )
        )
