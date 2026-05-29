"""Tests for the pdfplumber-based native-text extractor."""

from __future__ import annotations

from pathlib import Path

from font_analysis.extractors.text_pdf import extract_text_pages
from font_analysis.models import ExtractionSource, PageType


class TestExtractTextPages:
    """Validate extraction from the sample-text fixture."""

    def test_returns_one_page(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        assert len(pages) == 1

    def test_page_is_text_based(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        assert pages[0].page_type == PageType.TEXT_BASED

    def test_page_has_regions(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        assert len(pages[0].regions) >= 1

    def test_words_have_font_metadata(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        words = [w for r in pages[0].regions for l in r.lines for w in l.words]
        assert len(words) > 0
        for w in words:
            assert w.font is not None
            assert w.font.name is not None
            assert w.font.size_pt is not None

    def test_detects_helvetica_and_courier(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        font_names = {
            w.font.name
            for r in pages[0].regions
            for l in r.lines
            for w in l.words
            if w.font and w.font.name
        }
        assert any("Helvetica" in n for n in font_names), f"Expected Helvetica in {font_names}"
        assert any("Courier" in n for n in font_names), f"Expected Courier in {font_names}"

    def test_words_have_bounding_boxes(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        words = [w for r in pages[0].regions for l in r.lines for w in l.words]
        for w in words:
            assert w.bbox is not None
            assert w.bbox.width > 0
            assert w.bbox.height > 0

    def test_extraction_source_is_pdfplumber(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        words = [w for r in pages[0].regions for l in r.lines for w in l.words]
        for w in words:
            assert w.extraction_source == ExtractionSource.PDFPLUMBER

    def test_character_metadata_available(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        assert pages[0].supports_character_metadata is True
        words_with_chars = [
            w
            for r in pages[0].regions
            for l in r.lines
            for w in l.words
            if w.characters
        ]
        assert len(words_with_chars) > 0

    def test_bold_detection(self, sample_text_pdf: Path) -> None:
        pages = extract_text_pages(sample_text_pdf)
        bold_words = [
            w
            for r in pages[0].regions
            for l in r.lines
            for w in l.words
            if w.font and w.font.is_bold
        ]
        assert len(bold_words) > 0, "Expected at least one bold word from the header"
