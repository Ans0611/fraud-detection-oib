"""Tests for metadata_analysis.extractor."""

from unittest.mock import MagicMock, patch

import pytest

from metadata_analysis.extractor import extract_metadata


def _make_pypdf_info(
    title="Doc",
    author="Author",
    subject=None,
    creator="Word",
    producer="Quartz",
    creation_date="2026-01-15",
    modification_date="2026-01-15",
    keywords=None,
) -> MagicMock:
    """Build a mock PdfReader.metadata object."""
    info = MagicMock()
    info.title = title
    info.author = author
    info.subject = subject
    info.creator = creator
    info.producer = producer
    info.creation_date = creation_date
    info.modification_date = modification_date
    info.keywords = keywords
    return info


def _make_pymupdf_page(
    rotation: int = 0,
    width: float = 612.0,
    height: float = 792.0,
    fonts: list | None = None,
    images: list | None = None,
    has_annot: bool = False,
) -> MagicMock:
    """Build a mock pymupdf page object."""
    page = MagicMock()
    page.rotation = rotation

    rect = MagicMock()
    rect.width = width
    rect.height = height
    page.rect = rect

    mediabox = MagicMock()
    mediabox.__iter__ = MagicMock(return_value=iter([0, 0, width, height]))
    page.mediabox = mediabox

    cropbox = MagicMock()
    cropbox.__iter__ = MagicMock(return_value=iter([0, 0, width, height]))
    page.cropbox = cropbox

    page.get_fonts.return_value = fonts or []
    page.get_images.return_value = images or []

    if has_annot:
        annot = MagicMock()
        annot.type = (0, "Text")
        annot.info = {
            "content": "Note",
            "title": "Author",
            "creationDate": "2026-01-15",
            "modDate": "2026-01-15",
        }
        annot.next = None
        page.first_annot = annot
    else:
        page.first_annot = None

    return page


class TestExtractMetadata:
    """Tests for the extract_metadata function."""

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_basic_extraction(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        page = _make_pymupdf_page()
        doc = MagicMock()
        doc.metadata = {"format": "PDF 1.4"}
        doc.__len__ = MagicMock(return_value=1)
        doc.__getitem__ = MagicMock(return_value=page)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert result["document_metadata"]["author"] == "Author"
        assert result["document_metadata"]["creator"] == "Word"
        assert result["structure_metadata"]["page_count"] == 1
        assert result["structure_metadata"]["is_encrypted"] is False
        doc.close.assert_called_once()

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_extraction_no_info(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = None
        reader.pages = []
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=0)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert result["document_metadata"]["author"] is None
        assert result["document_metadata"]["creator"] is None

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_font_metadata_collected(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        fonts = [(10, "s", "n", "Arial", "TrueType", "WinAnsi", "embedded")]
        page = _make_pymupdf_page(fonts=fonts)
        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=1)
        doc.__getitem__ = MagicMock(return_value=page)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert len(result["font_metadata"]) == 1
        assert result["font_metadata"][0]["name"] == "Arial"

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_image_metadata_collected(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        images = [(5, 0, 100, 200, 8, "DeviceRGB", "", "img0")]
        page = _make_pymupdf_page(images=images)
        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=1)
        doc.__getitem__ = MagicMock(return_value=page)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert len(result["image_metadata"]) == 1
        assert result["image_metadata"][0]["width"] == 100
        assert result["image_metadata"][0]["colorspace"] == "DeviceRGB"

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_annotation_metadata_collected(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        page = _make_pymupdf_page(has_annot=True)
        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=1)
        doc.__getitem__ = MagicMock(return_value=page)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert len(result["annotation_metadata"]) == 1
        assert result["annotation_metadata"][0]["type"] == "Text"

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_pypdf_failure_returns_partial(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        mock_pdf_reader_cls.side_effect = Exception("corrupt")

        doc = MagicMock()
        doc.metadata = {"author": "fallback"}
        doc.__len__ = MagicMock(return_value=0)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("bad.pdf")

        assert result["document_metadata"] == {}
        assert result["xmp_metadata"] == {"author": "fallback"}

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_pymupdf_failure_returns_partial(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        mock_pymupdf.open.side_effect = Exception("corrupt")

        result = extract_metadata("bad.pdf")

        assert result["document_metadata"]["author"] == "Author"
        assert result["page_metadata"] == []

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_page_metadata_fields(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        page = _make_pymupdf_page(rotation=90, width=595.0, height=842.0)
        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=1)
        doc.__getitem__ = MagicMock(return_value=page)
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        page_meta = result["page_metadata"][0]
        assert page_meta["page_number"] == 1
        assert page_meta["rotation"] == 90
        assert page_meta["width"] == 595.0

    @patch("metadata_analysis.extractor.pymupdf")
    @patch("metadata_analysis.extractor.PdfReader")
    def test_multi_page_document(self, mock_pdf_reader_cls, mock_pymupdf) -> None:
        reader = MagicMock()
        reader.metadata = _make_pypdf_info()
        reader.pages = [MagicMock(), MagicMock()]
        reader.is_encrypted = False
        reader.pdf_header = "%PDF-1.4"
        mock_pdf_reader_cls.return_value = reader

        page1 = _make_pymupdf_page()
        page2 = _make_pymupdf_page()
        doc = MagicMock()
        doc.metadata = {}
        doc.__len__ = MagicMock(return_value=2)
        doc.__getitem__ = MagicMock(side_effect=[page1, page2])
        mock_pymupdf.open.return_value = doc

        result = extract_metadata("dummy.pdf")

        assert len(result["page_metadata"]) == 2
        assert result["page_metadata"][1]["page_number"] == 2
