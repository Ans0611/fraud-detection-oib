"""Tests for the LLM vision extraction adapter (replaces Azure DI tests)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from font_analysis.config import DEFAULT_FONT_FAMILY_ALIASES, LLMVisionConfig
from font_analysis.extractors.azure_di import (
    AzureExtractionError,
    AzureLayoutHints,
    _normalize_font_family,
    extract_azure_di_pages,
)
from font_analysis.models import ExtractionSource, PageType

_PATCH_OPENAI = "font_analysis.extractors.azure_di.OpenAI"
_PATCH_RASTERIZE = "font_analysis.vision.rasterize_page"
_PATCH_PYMUPDF_OPEN = "pymupdf.open"


def _llm_config() -> LLMVisionConfig:
    return LLMVisionConfig(api_key="test-key-000", base_url="", model="test-model")


def _mock_pymupdf_doc(page_count: int = 1) -> MagicMock:
    """Build a minimal mocked pymupdf document context manager."""
    doc = MagicMock()
    doc.page_count = page_count
    pages = []
    for _ in range(page_count):
        page = MagicMock()
        page.rect.width = 595.0
        page.rect.height = 842.0
        pages.append(page)
    doc.__iter__ = MagicMock(return_value=iter(pages))
    doc.__enter__ = MagicMock(return_value=doc)
    doc.__exit__ = MagicMock(return_value=False)
    return doc


def _mock_rasterize() -> MagicMock:
    result = MagicMock()
    result.image.save = MagicMock()
    return result


def _mock_llm_response(words: list[dict] | None = None) -> MagicMock:
    if words is None:
        words = [
            {
                "text": "TestWord",
                "x_frac": 0.1,
                "y_frac": 0.1,
                "w_frac": 0.05,
                "h_frac": 0.02,
                "font_name": "Arial",
                "is_bold": True,
                "is_italic": False,
            }
        ]
    payload = json.dumps({"page_width_pt": 595, "page_height_pt": 842, "words": words})
    choice = MagicMock()
    choice.message.content = payload
    response = MagicMock()
    response.choices = [choice]
    return response


class TestLLMVisionExtraction:
    """Validate LLM vision extraction adapter with mocked service responses."""

    @patch(_PATCH_OPENAI)
    @patch(_PATCH_RASTERIZE)
    @patch(_PATCH_PYMUPDF_OPEN)
    def test_extract_returns_page_records(
        self,
        mock_open: MagicMock,
        mock_rasterize: MagicMock,
        mock_client_cls: MagicMock,
        tmp_path: Path,
    ) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        mock_open.return_value = _mock_pymupdf_doc()
        mock_rasterize.return_value = _mock_rasterize()
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = _mock_llm_response()
        mock_client_cls.return_value = mock_client

        pages, hints = extract_azure_di_pages(pdf_file, _llm_config())

        assert len(pages) == 1
        assert pages[0].page_type == PageType.IMAGE_BASED
        assert pages[0].page_number == 1
        assert isinstance(hints, AzureLayoutHints)

    @patch(_PATCH_OPENAI)
    @patch(_PATCH_RASTERIZE)
    @patch(_PATCH_PYMUPDF_OPEN)
    def test_words_have_extraction_source(
        self,
        mock_open: MagicMock,
        mock_rasterize: MagicMock,
        mock_client_cls: MagicMock,
        tmp_path: Path,
    ) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        mock_open.return_value = _mock_pymupdf_doc()
        mock_rasterize.return_value = _mock_rasterize()
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = _mock_llm_response()
        mock_client_cls.return_value = mock_client

        pages, _ = extract_azure_di_pages(pdf_file, _llm_config())

        words = [w for r in pages[0].regions for line in r.lines for w in line.words]
        assert len(words) >= 1
        assert words[0].text == "TestWord"
        assert words[0].extraction_source == ExtractionSource.AZURE_DI

    @patch(_PATCH_OPENAI)
    @patch(_PATCH_RASTERIZE)
    @patch(_PATCH_PYMUPDF_OPEN)
    def test_font_metadata_populated(
        self,
        mock_open: MagicMock,
        mock_rasterize: MagicMock,
        mock_client_cls: MagicMock,
        tmp_path: Path,
    ) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        mock_open.return_value = _mock_pymupdf_doc()
        mock_rasterize.return_value = _mock_rasterize()
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = _mock_llm_response()
        mock_client_cls.return_value = mock_client

        pages, _ = extract_azure_di_pages(pdf_file, _llm_config())

        words = [w for r in pages[0].regions for line in r.lines for w in line.words]
        styled = [w for w in words if w.font and w.font.name is not None]
        assert len(styled) >= 1
        assert styled[0].font.name == "Arial"
        assert styled[0].font.is_bold is True

    @patch(_PATCH_OPENAI)
    @patch(_PATCH_RASTERIZE)
    @patch(_PATCH_PYMUPDF_OPEN)
    def test_llm_error_degrades_to_empty_page(
        self,
        mock_open: MagicMock,
        mock_rasterize: MagicMock,
        mock_client_cls: MagicMock,
        tmp_path: Path,
    ) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        mock_open.return_value = _mock_pymupdf_doc()
        mock_rasterize.return_value = _mock_rasterize()
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("Service unavailable")
        mock_client_cls.return_value = mock_client

        pages, _ = extract_azure_di_pages(pdf_file, _llm_config())

        assert len(pages) == 1
        assert pages[0].regions == []

    def test_unconfigured_raises_error(self, tmp_path: Path) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        config = LLMVisionConfig()  # no api_key
        with pytest.raises(AzureExtractionError):
            extract_azure_di_pages(pdf_file, config)

    @patch(_PATCH_OPENAI)
    @patch(_PATCH_RASTERIZE)
    @patch(_PATCH_PYMUPDF_OPEN)
    def test_empty_word_list_produces_no_words(
        self,
        mock_open: MagicMock,
        mock_rasterize: MagicMock,
        mock_client_cls: MagicMock,
        tmp_path: Path,
    ) -> None:
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")

        mock_open.return_value = _mock_pymupdf_doc()
        mock_rasterize.return_value = _mock_rasterize()
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = _mock_llm_response(words=[])
        mock_client_cls.return_value = mock_client

        pages, _ = extract_azure_di_pages(pdf_file, _llm_config())

        words = [w for r in pages[0].regions for line in r.lines for w in line.words]
        assert words == []


class TestFontFamilyNormalization:
    """Validate font family alias normalization."""

    def test_known_alias_maps_to_canonical(self) -> None:
        assert _normalize_font_family("Helvetica", DEFAULT_FONT_FAMILY_ALIASES) == "Arial"

    def test_alias_is_case_insensitive(self) -> None:
        assert _normalize_font_family("helvetica", DEFAULT_FONT_FAMILY_ALIASES) == "Arial"
        assert _normalize_font_family("HELVETICA", DEFAULT_FONT_FAMILY_ALIASES) == "Arial"

    def test_canonical_name_passes_through(self) -> None:
        assert _normalize_font_family("Arial", DEFAULT_FONT_FAMILY_ALIASES) == "Arial"

    def test_unknown_font_passes_through(self) -> None:
        assert _normalize_font_family("Comic Sans MS", DEFAULT_FONT_FAMILY_ALIASES) == "Comic Sans MS"

    def test_none_aliases_returns_original(self) -> None:
        assert _normalize_font_family("Helvetica", None) == "Helvetica"

    def test_empty_aliases_returns_original(self) -> None:
        assert _normalize_font_family("Helvetica", {}) == "Helvetica"

    def test_custom_alias_map(self) -> None:
        custom = {"Roboto Slab": "Roboto"}
        assert _normalize_font_family("Roboto Slab", custom) == "Roboto"
        assert _normalize_font_family("Roboto", custom) == "Roboto"

    def test_css_font_stack_collapses_to_first_canonical(self) -> None:
        result = _normalize_font_family("Arial, Helvetica, Tahoma, sans-serif", DEFAULT_FONT_FAMILY_ALIASES)
        assert result == "Arial"

    def test_css_font_stack_variant_also_collapses(self) -> None:
        result = _normalize_font_family("Arial, Helvetica, sans-serif", DEFAULT_FONT_FAMILY_ALIASES)
        assert result == "Arial"

    def test_css_stack_with_unknown_first_font_keeps_it(self) -> None:
        result = _normalize_font_family("Georgia, serif", DEFAULT_FONT_FAMILY_ALIASES)
        assert result == "Georgia"

    def test_generic_css_only_returns_original(self) -> None:
        result = _normalize_font_family("sans-serif", DEFAULT_FONT_FAMILY_ALIASES)
        assert result == "sans-serif"

    def test_strips_generic_css_families(self) -> None:
        result = _normalize_font_family("Courier, monospace", DEFAULT_FONT_FAMILY_ALIASES)
        assert result == "Courier New"
