"""Upload endpoint router — API-01 (file upload) and API-02 (combined response)."""

import logging

from fastapi import APIRouter, Depends, UploadFile

from language_tool.api.dependencies import get_orchestration_adapter, verify_api_key
from language_tool.contracts.errors import ErrorResponse
from language_tool.contracts.pipeline import PipelineResult
from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/api/v1/analyze",
    response_model=PipelineResult,
    responses={
        401: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def analyze_document(
    file: UploadFile,
    _api_key: str = Depends(verify_api_key),
    adapter: ApiOrchestrationAdapter = Depends(get_orchestration_adapter),
) -> PipelineResult:
    """Upload a document for language quality analysis.

    Args:
        file: Multipart file upload.
        _api_key: Validated API key (injected by dependency).
        adapter: Orchestration adapter (injected by dependency).

    Returns:
        Collated pipeline result from all analysis tools.
    """
    file_content = await file.read()
    file_name = file.filename or "unknown"
    content_type = file.content_type or "application/octet-stream"

    logger.info(
        "Analyze request: file_name=%s, content_type=%s",
        file_name,
        content_type,
    )

    return await adapter.process(
        file_content=file_content,
        file_name=file_name,
        content_type=content_type,
    )


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness probe endpoint.

    Returns:
        Simple status object.
    """
    return {"status": "ok"}
