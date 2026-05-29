"""Tests for PR review findings (RI-01 through RI-10)."""

import json

import pytest
from unittest.mock import AsyncMock, MagicMock

from language_tool.analyzers.grammar_coherence import (
    GrammarCoherenceAnalyzer,
    GrammarCoherenceDetail,
    PageCoherenceScore,
    _parse_response,
    _detect_outliers,
)
from language_tool.analyzers.llm_spell_check import _parse_spell_score
from language_tool.config import LanguageToolConfig
from language_tool.contracts.errors import ApiValidationError
from language_tool.contracts.extraction import (
    ExtractionRequest,
    ExtractionResult,
    PageText,
)
from language_tool.contracts.language_scores import (
    GrammarOutputV1,
    SpellCheckerOutputV1,
)
from language_tool.orchestration.api_adapter import (
    ApiOrchestrationAdapter,
    _MAX_FILE_SIZE_BYTES,
    _validate_request,
)
from language_tool.orchestration.core import LanguageOrchestrator, _merge_scores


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
            PageText(page_number=1, text="Employee Name: John Doe\nSalary: $5000")
        ],
    )


# ---------------------------------------------------------------------------
# RI-01: Redundant LLM calls — verify single LLM call path
# ---------------------------------------------------------------------------


class TestRI01SingleLLMCall:
    """Verify the orchestrator calls analyze_detailed once instead of twice."""

    @pytest.mark.asyncio
    async def test_grammar_analyzer_called_once(self):
        config = _make_config()
        extraction = _make_extraction()
        request = ExtractionRequest(
            file_content=b"fake-pdf",
            file_name="payslip.pdf",
            content_type="application/pdf",
        )

        adi_mock = MagicMock()
        adi_mock.extract = AsyncMock(return_value=extraction)

        spell_mock = MagicMock()
        spell_mock.analyze = AsyncMock(
            return_value=SpellCheckerOutputV1(
                document_type="payslip", spell_score=0.95, spell_findings=[]
            )
        )

        grammar_detail = GrammarCoherenceDetail(
            document_type="payslip",
            global_score=0.90,
            page_scores=[PageCoherenceScore(page_number=1, score=0.90)],
            reasoning=["Good grammar"],
        )
        grammar_mock = MagicMock(spec=GrammarCoherenceAnalyzer)
        grammar_mock.analyze_detailed = AsyncMock(return_value=grammar_detail)
        # analyze should NOT be called
        grammar_mock.analyze = AsyncMock()

        orchestrator = LanguageOrchestrator(
            config,
            adi_adapter=adi_mock,
            spell_analyzer=spell_mock,
            grammar_analyzer=grammar_mock,
        )
        result = await orchestrator.run(request)

        adi_mock.extract.assert_awaited_once_with(request)
        grammar_mock.analyze_detailed.assert_awaited_once_with(extraction)
        grammar_mock.analyze.assert_not_awaited()
        assert result.grammar_score == 0.90
        assert result.spell_score == 0.95


# ---------------------------------------------------------------------------
# RI-06: File size validation
# ---------------------------------------------------------------------------


class TestRI06FileSizeValidation:
    def test_rejects_oversized_file(self):
        oversized = b"x" * (_MAX_FILE_SIZE_BYTES + 1)
        with pytest.raises(ApiValidationError) as exc_info:
            _validate_request(oversized, "application/pdf")
        assert exc_info.value.error_response.error.code == "FILE_TOO_LARGE"

    def test_accepts_file_at_limit(self):
        at_limit = b"x" * _MAX_FILE_SIZE_BYTES
        _validate_request(at_limit, "application/pdf")  # should not raise

    def test_rejects_empty_file(self):
        with pytest.raises(ApiValidationError) as exc_info:
            _validate_request(b"", "application/pdf")
        assert exc_info.value.error_response.error.code == "EMPTY_CONTENT"

    def test_rejects_unsupported_content_type(self):
        with pytest.raises(ApiValidationError) as exc_info:
            _validate_request(b"data", "text/plain")
        assert exc_info.value.error_response.error.code == "UNSUPPORTED_CONTENT_TYPE"

    @pytest.mark.asyncio
    async def test_adapter_rejects_oversized_file(self):
        config = _make_config()
        adapter = ApiOrchestrationAdapter(config)
        oversized = b"x" * (_MAX_FILE_SIZE_BYTES + 1)

        with pytest.raises(ApiValidationError) as exc_info:
            await adapter.process(
                file_content=oversized,
                file_name="big.pdf",
                content_type="application/pdf",
            )
        assert exc_info.value.error_response.error.code == "FILE_TOO_LARGE"


# ---------------------------------------------------------------------------
# RI-08: Spell score — trust LLM score, fallback when missing
# ---------------------------------------------------------------------------


class TestRI08SpellScoreParsing:
    def test_trusts_llm_computed_score(self):
        raw = json.dumps({
            "total_words": 100,
            "misspelled": [{"word": "Pensin", "correction": "Pension"}],
            "spell_score": 0.99,
        })
        score, findings = _parse_spell_score(raw, "payslip", "")
        assert score == 0.99
        assert len(findings) == 1

    def test_fallback_when_llm_score_missing(self):
        raw = json.dumps({
            "total_words": 100,
            "misspelled": [{"word": "Pensin", "correction": "Pension"}],
        })
        score, findings = _parse_spell_score(raw, "payslip", "")
        # Fallback: (100 - 1) / 100 = 0.99
        assert score == 0.99
        assert len(findings) == 1

    def test_perfect_score_no_errors(self):
        raw = json.dumps({
            "total_words": 50,
            "misspelled": [],
            "spell_score": 1.0,
        })
        score, findings = _parse_spell_score(raw, "payslip", "")
        assert score == 1.0
        assert findings == []

    def test_zero_total_words_fallback(self):
        raw = json.dumps({"total_words": 0, "misspelled": []})
        score, _ = _parse_spell_score(raw, "payslip", "")
        assert score == 1.0

    def test_clamps_score_above_one(self):
        raw = json.dumps({
            "total_words": 10,
            "misspelled": [],
            "spell_score": 1.5,
        })
        score, _ = _parse_spell_score(raw, "payslip", "")
        assert score == 1.0

    def test_clamps_score_below_zero(self):
        raw = json.dumps({
            "total_words": 10,
            "misspelled": [],
            "spell_score": -0.5,
        })
        score, _ = _parse_spell_score(raw, "payslip", "")
        assert score == 0.0

    def test_invalid_json_raises_value_error(self):
        with pytest.raises(ValueError, match="invalid JSON"):
            _parse_spell_score("not json", "payslip", "")


# ---------------------------------------------------------------------------
# Core _merge_scores tests
# ---------------------------------------------------------------------------


class TestMergeScores:
    def test_high_scores_produce_low_risk(self):
        spell = SpellCheckerOutputV1(
            document_type="payslip", spell_score=0.95, spell_findings=[]
        )
        grammar = GrammarOutputV1(document_type="payslip", grammar_score=0.92)
        detail = GrammarCoherenceDetail(
            document_type="payslip",
            global_score=0.92,
            reasoning=["Good grammar"],
        )
        result = _merge_scores(
            document_type="payslip", spell=spell, grammar=grammar, detail=detail
        )
        assert result.risk == "low"
        assert result.final_language_quality_score == round(
            (0.95 + 0.92) / 2, 4)

    def test_medium_scores_produce_medium_risk(self):
        spell = SpellCheckerOutputV1(
            document_type="payslip", spell_score=0.75, spell_findings=["'Pensin' -> 'Pension'"]
        )
        grammar = GrammarOutputV1(document_type="payslip", grammar_score=0.70)
        detail = GrammarCoherenceDetail(
            document_type="payslip",
            global_score=0.70,
            reasoning=["Some issues"],
        )
        result = _merge_scores(
            document_type="payslip", spell=spell, grammar=grammar, detail=detail
        )
        assert result.risk == "medium"

    def test_low_scores_produce_high_risk(self):
        spell = SpellCheckerOutputV1(
            document_type="payslip", spell_score=0.30, spell_findings=["many errors"]
        )
        grammar = GrammarOutputV1(document_type="payslip", grammar_score=0.30)
        detail = GrammarCoherenceDetail(
            document_type="payslip",
            global_score=0.30,
            reasoning=["Many errors"],
        )
        result = _merge_scores(
            document_type="payslip", spell=spell, grammar=grammar, detail=detail
        )
        assert result.risk == "high"

    def test_spell_findings_appear_in_reasoning(self):
        spell = SpellCheckerOutputV1(
            document_type="payslip",
            spell_score=0.90,
            spell_findings=["'Pensin' -> 'Pension'"],
        )
        grammar = GrammarOutputV1(document_type="payslip", grammar_score=0.95)
        detail = GrammarCoherenceDetail(
            document_type="payslip", global_score=0.95, reasoning=[]
        )
        result = _merge_scores(
            document_type="payslip", spell=spell, grammar=grammar, detail=detail
        )
        assert any("Pensin" in r for r in result.reasoning)


# ---------------------------------------------------------------------------
# Grammar coherence _parse_response and _detect_outliers tests
# ---------------------------------------------------------------------------


class TestGrammarCoherenceParsing:
    def test_parse_valid_response(self):
        raw = json.dumps({
            "global_score": 0.85,
            "page_scores": [
                {"page_number": 1, "score": 0.90},
                {"page_number": 2, "score": 0.80},
            ],
            "reasoning": ["Good overall grammar"],
        })
        detail = _parse_response(raw, "payslip")
        assert detail.document_type == "payslip"
        assert len(detail.page_scores) == 2

    def test_parse_invalid_json_raises(self):
        with pytest.raises(ValueError, match="invalid JSON"):
            _parse_response("not json", "payslip")

    def test_detect_outliers_single_page_below_threshold(self):
        pages = [PageCoherenceScore(page_number=1, score=0.3)]
        outliers = _detect_outliers(pages, [0.3])
        assert 1 in outliers
        assert pages[0].is_outlier is True

    def test_detect_outliers_no_outliers(self):
        pages = [
            PageCoherenceScore(page_number=1, score=0.9),
            PageCoherenceScore(page_number=2, score=0.88),
        ]
        outliers = _detect_outliers(pages, [0.9, 0.88])
        assert outliers == []


# ---------------------------------------------------------------------------
# RI-04: ExtractionRequest.file_content excluded from serialization
# ---------------------------------------------------------------------------


class TestRI04BytesSerialization:
    def test_file_content_excluded_from_model_dump(self):
        req = ExtractionRequest(
            file_content=b"raw-bytes",
            file_name="test.pdf",
            content_type="application/pdf",
        )
        dumped = req.model_dump()
        assert "file_content" not in dumped

    def test_file_content_accessible_as_attribute(self):
        req = ExtractionRequest(
            file_content=b"raw-bytes",
            file_name="test.pdf",
            content_type="application/pdf",
        )
        assert req.file_content == b"raw-bytes"


# ---------------------------------------------------------------------------
# RI-09: AuthContext removed — import should fail
# ---------------------------------------------------------------------------


class TestRI09AuthContextRemoved:
    def test_auth_module_not_importable(self):
        with pytest.raises(ImportError):
            from language_tool.contracts.auth import AuthContext  # noqa: F401
