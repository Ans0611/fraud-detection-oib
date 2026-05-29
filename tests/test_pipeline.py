"""Tests for the pipeline orchestrator and updated API adapter."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from language_tool.adapters.adi_adapter import AdiAdapterError
from language_tool.config import LanguageToolConfig
from language_tool.contracts.errors import ApiValidationError, ErrorDetail, ErrorResponse
from language_tool.contracts.extraction import (
    ExtractionRequest,
)
from language_tool.contracts.language_scores import LanguageScoresV1
from language_tool.contracts.pipeline import PipelineResult
from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter
from language_tool.orchestration.pipeline import PipelineOrchestrator


def _make_config() -> LanguageToolConfig:
    return LanguageToolConfig(
        llm_key="test-key",
        llm_model="gpt-4o",
    )


def _make_request() -> ExtractionRequest:
    return ExtractionRequest(
        file_content=b"fake-pdf-content",
        file_name="payslip.pdf",
        content_type="application/pdf",
    )


def _make_language_scores() -> LanguageScoresV1:
    return LanguageScoresV1(
        document_type="payslip",
        spell_score=0.95,
        grammar_score=0.90,
        final_language_quality_score=0.925,
        reasoning=["Spell score: 0.9500", "Grammar score: 0.9000"],
        risk="low",
        risk_reason="Language quality score 0.9250 indicates minimal issues.",
    )


@pytest.fixture
def config():
    return _make_config()


@pytest.fixture
def request_obj():
    return _make_request()


@pytest.fixture
def language_scores():
    return _make_language_scores()


# ---------------------------------------------------------------------------
# PipelineResult contract tests
# ---------------------------------------------------------------------------


class TestPipelineResult:
    def test_defaults(self):
        result = PipelineResult(document_type="unknown")
        assert result.language is None
        assert result.tool_errors == {}

    def test_with_language(self, language_scores):
        result = PipelineResult(
            document_type="payslip", language=language_scores
        )
        assert result.language.spell_score == 0.95
        assert result.document_type == "payslip"


# ---------------------------------------------------------------------------
# PipelineOrchestrator.execute (passes raw request to tools)
# ---------------------------------------------------------------------------


class TestPipelineOrchestratorExecute:
    @pytest.mark.asyncio
    async def test_passes_raw_request_to_language_tool(
        self, config, request_obj, language_scores
    ):
        orchestrator = PipelineOrchestrator(config)
        orchestrator._language = MagicMock()
        orchestrator._language.run = AsyncMock(return_value=language_scores)

        result = await orchestrator.execute(request_obj)

        assert isinstance(result, PipelineResult)
        assert result.document_type == "payslip"
        assert result.language is not None
        assert result.language.spell_score == 0.95
        assert result.language.grammar_score == 0.90
        assert result.tool_errors == {}
        orchestrator._language.run.assert_awaited_once_with(request_obj)

    @pytest.mark.asyncio
    async def test_captures_language_tool_failure(self, config, request_obj):
        orchestrator = PipelineOrchestrator(config)
        orchestrator._language = MagicMock()
        orchestrator._language.run = AsyncMock(
            side_effect=ValueError("LLM returned invalid JSON")
        )

        result = await orchestrator.execute(request_obj)

        assert isinstance(result, PipelineResult)
        assert result.language is None
        assert "language" in result.tool_errors
        assert "invalid JSON" in result.tool_errors["language"]

    @pytest.mark.asyncio
    async def test_captures_adi_error_as_tool_failure(self, config, request_obj):
        orchestrator = PipelineOrchestrator(config)
        orchestrator._language = MagicMock()
        orchestrator._language.run = AsyncMock(
            side_effect=AdiAdapterError(
                ErrorResponse(
                    error=ErrorDetail(
                        code="ADI_ERROR",
                        message="ADI failed",
                        target="adi",
                    )
                )
            )
        )

        result = await orchestrator.execute(request_obj)

        assert result.language is None
        assert "language" in result.tool_errors
        assert "ADI failed" in result.tool_errors["language"]


# ---------------------------------------------------------------------------
# ApiOrchestrationAdapter tests
# ---------------------------------------------------------------------------


class TestApiOrchestrationAdapter:
    @pytest.mark.asyncio
    async def test_process_validates_and_delegates(
        self, config, language_scores
    ):
        adapter = ApiOrchestrationAdapter(config)
        pipeline_result = PipelineResult(
            document_type="payslip", language=language_scores
        )
        adapter._pipeline = MagicMock()
        adapter._pipeline.execute = AsyncMock(return_value=pipeline_result)

        result = await adapter.process(
            file_content=b"fake-pdf",
            file_name="payslip.pdf",
            content_type="application/pdf",
        )

        assert isinstance(result, PipelineResult)
        assert result.language is not None
        adapter._pipeline.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_empty_content(self, config):
        adapter = ApiOrchestrationAdapter(config)
        with pytest.raises(ApiValidationError) as exc_info:
            await adapter.process(
                file_content=b"",
                file_name="payslip.pdf",
                content_type="application/pdf",
            )
        assert exc_info.value.error_response.error.code == "EMPTY_CONTENT"

    @pytest.mark.asyncio
    async def test_rejects_unsupported_content_type(self, config):
        adapter = ApiOrchestrationAdapter(config)
        with pytest.raises(ApiValidationError) as exc_info:
            await adapter.process(
                file_content=b"hello",
                file_name="file.txt",
                content_type="text/plain",
            )
        assert (
            exc_info.value.error_response.error.code
            == "UNSUPPORTED_CONTENT_TYPE"
        )
