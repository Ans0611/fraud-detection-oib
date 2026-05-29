"""End-to-end API tests for the Language Tool (TEST-02).

Validates the full upload-to-response flow through the FastAPI /api/v1/analyze
endpoint.  External services (ADI, Azure OpenAI) are mocked; validation,
routing, serialization, and orchestration run for real.
"""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from language_tool.analyzers.grammar_coherence import (
    GrammarCoherenceAnalyzer,
    GrammarCoherenceDetail,
    PageCoherenceScore,
)
from language_tool.api.app import app
from language_tool.api.dependencies import get_orchestration_adapter, verify_api_key
from language_tool.config import LanguageToolConfig
from language_tool.contracts.extraction import ExtractionResult, PageText
from language_tool.contracts.language_scores import SpellCheckerOutputV1
from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter
from language_tool.orchestration.core import LanguageOrchestrator
from language_tool.orchestration.pipeline import PipelineOrchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_config() -> LanguageToolConfig:
    return LanguageToolConfig(
        llm_key="test-key",
        llm_model="gpt-4o",
    )


def _make_extraction() -> ExtractionResult:
    return ExtractionResult(
        document_type="payslip",
        status="success",
        full_text="Employee Name: John Doe\nSalary: $5000",
        pages=[
            PageText(
                page_number=1,
                text="Employee Name: John Doe\nSalary: $5000",
            )
        ],
    )


def _make_spell_result() -> SpellCheckerOutputV1:
    return SpellCheckerOutputV1(
        document_type="payslip",
        spell_score=0.95,
        spell_findings=["'Pensin' -> 'Pension' (body, penalty=2.5)"],
    )


def _make_grammar_detail() -> GrammarCoherenceDetail:
    return GrammarCoherenceDetail(
        document_type="payslip",
        global_score=0.90,
        page_scores=[PageCoherenceScore(page_number=1, score=0.90)],
        reasoning=["Good grammar overall"],
    )


def _build_mock_adapter() -> ApiOrchestrationAdapter:
    """Build a real adapter chain with mocked external services.

    Uses LanguageOrchestrator dependency injection to avoid creating real
    Azure clients.  Validation, routing, and orchestration run for real.
    """
    config = _make_config()

    mock_adi = MagicMock()
    mock_adi.extract = AsyncMock(return_value=_make_extraction())
    mock_adi.close = AsyncMock()

    mock_spell = MagicMock()
    mock_spell.analyze = AsyncMock(return_value=_make_spell_result())

    mock_grammar = MagicMock(spec=GrammarCoherenceAnalyzer)
    mock_grammar.analyze_detailed = AsyncMock(
        return_value=_make_grammar_detail()
    )

    orch = LanguageOrchestrator(
        config,
        adi_adapter=mock_adi,
        spell_analyzer=mock_spell,
        grammar_analyzer=mock_grammar,
    )

    # Assemble adapter → pipeline → orchestrator without real client creation.
    adapter = ApiOrchestrationAdapter.__new__(ApiOrchestrationAdapter)
    adapter._pipeline = PipelineOrchestrator.__new__(PipelineOrchestrator)
    adapter._pipeline._language = orch
    return adapter


@asynccontextmanager
async def _test_client(*, adapter=None, bypass_auth=True):
    """Yield an httpx ``AsyncClient`` pointed at the FastAPI app.

    Args:
        adapter: Override adapter; defaults to ``_build_mock_adapter()``.
        bypass_auth: When True the API-key check is skipped.
    """
    if adapter is None:
        adapter = _build_mock_adapter()
    if bypass_auth:
        app.dependency_overrides[verify_api_key] = lambda: "test-key"
    app.dependency_overrides[get_orchestration_adapter] = lambda: adapter
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# E2E happy path: upload → analyze → response
# ---------------------------------------------------------------------------


class TestE2EAnalyze:
    @pytest.mark.asyncio
    async def test_upload_pdf_returns_language_scores(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake-pdf",
                                "application/pdf")},
            )

        assert response.status_code == 200
        body = response.json()
        assert body["document_type"] == "payslip"
        assert body["tool_errors"] == {}

        lang = body["language"]
        assert lang["schema_version"] == "1.0.0"
        assert lang["spell_score"] == 0.95
        assert lang["grammar_score"] == 0.90
        assert lang["final_language_quality_score"] == 0.925
        assert lang["risk"] == "low"
        assert isinstance(lang["risk_reason"], str)
        assert len(lang["reasoning"]) > 0

    @pytest.mark.asyncio
    async def test_upload_jpeg_accepted(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("receipt.jpg", b"fake-jpeg", "image/jpeg")},
            )

        assert response.status_code == 200
        assert response.json()["language"] is not None

    @pytest.mark.asyncio
    async def test_spell_findings_in_reasoning(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake-pdf",
                                "application/pdf")},
            )

        reasoning = response.json()["language"]["reasoning"]
        assert any("Pensin" in r for r in reasoning)

    @pytest.mark.asyncio
    async def test_response_schema_complete(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake-pdf",
                                "application/pdf")},
            )

        body = response.json()
        assert "document_type" in body
        assert "language" in body
        assert "tool_errors" in body

        lang = body["language"]
        for field in (
            "schema_version", "document_type", "spell_score",
            "grammar_score", "final_language_quality_score",
            "reasoning", "risk", "risk_reason",
        ):
            assert field in lang, f"Missing field: {field}"


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------


class TestHealthEndpoint:
    @pytest.mark.asyncio
    async def test_health_returns_ok(self):
        async with _test_client() as client:
            response = await client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


class TestAuthentication:
    @pytest.mark.asyncio
    async def test_missing_api_key_returns_422(self, monkeypatch):
        monkeypatch.setenv("LANGUAGE_TOOL_API_KEY", "correct-key")
        async with _test_client(bypass_auth=False) as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake", "application/pdf")},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_api_key_returns_401(self, monkeypatch):
        monkeypatch.setenv("LANGUAGE_TOOL_API_KEY", "correct-key")
        async with _test_client(bypass_auth=False) as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake", "application/pdf")},
                headers={"X-API-Key": "wrong-key"},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_valid_api_key_succeeds(self, monkeypatch):
        monkeypatch.setenv("LANGUAGE_TOOL_API_KEY", "correct-key")
        async with _test_client(bypass_auth=False) as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake", "application/pdf")},
                headers={"X-API-Key": "correct-key"},
            )

        assert response.status_code == 200


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


class TestInputValidation:
    @pytest.mark.asyncio
    async def test_empty_file_returns_422(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("empty.pdf", b"", "application/pdf")},
            )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "EMPTY_CONTENT"

    @pytest.mark.asyncio
    async def test_unsupported_type_returns_422(self):
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("doc.txt", b"hello", "text/plain")},
            )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "UNSUPPORTED_CONTENT_TYPE"

    @pytest.mark.asyncio
    async def test_oversized_file_returns_422(self):
        oversized = b"x" * (50 * 1024 * 1024 + 1)
        async with _test_client() as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("big.pdf", oversized, "application/pdf")},
            )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "FILE_TOO_LARGE"

    @pytest.mark.asyncio
    async def test_missing_file_returns_422(self):
        async with _test_client() as client:
            response = await client.post("/api/v1/analyze")

        assert response.status_code == 422


# ---------------------------------------------------------------------------
# Tool failure propagation
# ---------------------------------------------------------------------------


class TestToolFailurePropagation:
    @pytest.mark.asyncio
    async def test_adi_failure_captured_in_tool_errors(self):
        adapter = _build_mock_adapter()
        adapter._pipeline._language._adi_adapter.extract = AsyncMock(
            side_effect=ValueError("ADI service unavailable")
        )

        async with _test_client(adapter=adapter) as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake", "application/pdf")},
            )

        assert response.status_code == 200
        body = response.json()
        assert body["language"] is None
        assert "language" in body["tool_errors"]

    @pytest.mark.asyncio
    async def test_llm_failure_captured_in_tool_errors(self):
        adapter = _build_mock_adapter()
        adapter._pipeline._language._spell_analyzer.analyze = AsyncMock(
            side_effect=RuntimeError("LLM timeout")
        )

        async with _test_client(adapter=adapter) as client:
            response = await client.post(
                "/api/v1/analyze",
                files={"file": ("payslip.pdf", b"fake", "application/pdf")},
            )

        assert response.status_code == 200
        body = response.json()
        assert body["language"] is None
        assert "language" in body["tool_errors"]
