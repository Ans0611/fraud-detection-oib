"""FastAPI application factory for the Language Tool API."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from language_tool.api.upload import router
from language_tool.contracts.errors import (
    ApiValidationError,
    ErrorDetail,
    ErrorResponse,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Create the singleton adapter at startup and close it on shutdown."""
    from language_tool.api.dependencies import get_config
    from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter

    adapter = ApiOrchestrationAdapter(get_config())
    application.state.adapter = adapter
    logger.info("Adapter initialised — ADI and LLM clients ready")
    yield
    await adapter.close()
    logger.info("Adapter closed — all client sessions released")


app = FastAPI(title="Language Tool API", version="1.0.0", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(ApiValidationError)
async def validation_error_handler(
    _request: Request, exc: ApiValidationError,
) -> JSONResponse:
    """Handle validation/pipeline errors with a 422 response."""
    logger.error(
        "Validation/pipeline error: %s", exc.error_response.error.message,
    )
    return JSONResponse(
        status_code=422,
        content=exc.error_response.model_dump(),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    _request: Request, exc: Exception,
) -> JSONResponse:
    """Catch-all handler for unexpected exceptions."""
    logger.exception("Unhandled exception")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error=ErrorDetail(
                code="INTERNAL_ERROR",
                message=str(exc),
                target="global",
            ),
        ).model_dump(),
    )
