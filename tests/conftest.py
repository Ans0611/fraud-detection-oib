"""Shared fixtures for metadata_analysis and font_analysis tests."""

from __future__ import annotations
from pathlib import Path

import pytest

from metadata_analysis.config import AnalysisConfig

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "Final images" / "metadata"

SAMPLE_SUSPICIOUS = SAMPLE_DIR / "Metadata suspicious origin.pdf"
SAMPLE_EDITED = SAMPLE_DIR / "Metadata_document edited.pdf"
SAMPLE_PAYSLIP = SAMPLE_DIR / "Payslip 2_font mismatch_spelling mistake_Edited.pdf"


@pytest.fixture()
def default_analysis_config() -> AnalysisConfig:
    """Return a default AnalysisConfig."""
    return AnalysisConfig()


@pytest.fixture()
def sample_document_metadata() -> dict:
    """Return a realistic document metadata dict."""
    return {
        "document_metadata": {
            "title": "Test Document",
            "author": "John Doe",
            "subject": None,
            "creator": "Microsoft Word",
            "producer": "macOS Quartz PDFContext",
            "creation_date": "2026-01-15 10:00:00",
            "modification_date": "2026-01-15 10:00:00",
            "keywords": None,
        },
        "structure_metadata": {
            "page_count": 1,
            "is_encrypted": False,
            "pdf_version": "%PDF-1.4",
        },
        "xmp_metadata": {},
        "page_metadata": [],
        "font_metadata": [],
        "image_metadata": [],
        "annotation_metadata": [],
    }


@pytest.fixture()
def empty_metadata() -> dict:
    """Return metadata with all identity fields empty."""
    return {
        "document_metadata": {
            "title": None,
            "author": None,
            "subject": None,
            "creator": None,
            "producer": None,
            "creation_date": None,
            "modification_date": None,
            "keywords": None,
        },
        "structure_metadata": {},
        "xmp_metadata": {},
        "page_metadata": [],
        "font_metadata": [],
        "image_metadata": [],
        "annotation_metadata": [],
    }


@pytest.fixture()
def suspicious_metadata() -> dict:
    """Return metadata where creator matches a suspicious tool."""
    return {
        "document_metadata": {
            "title": None,
            "author": None,
            "subject": None,
            "creator": "Adobe Photoshop CC 2024",
            "producer": "Adobe Photoshop CC 2024",
            "creation_date": "2026-03-01 09:00:00",
            "modification_date": "2026-03-08 14:30:00",
            "keywords": None,
        },
        "structure_metadata": {},
        "xmp_metadata": {},
        "page_metadata": [],
        "font_metadata": [],
        "image_metadata": [],
        "annotation_metadata": [],
    }


@pytest.fixture()
def single_revision() -> list[dict]:
    """Return a single-revision list."""
    return [
        {
            "xref_offset": 1000,
            "prev_pointer": None,
            "metadata": {
                "Author": "John Doe",
                "Creator": "Microsoft Word",
                "Producer": "macOS Quartz PDFContext",
                "CreationDate": "2026-01-15 10:00:00",
                "ModDate": "2026-01-15 10:00:00",
            },
        }
    ]


@pytest.fixture()
def multiple_revisions() -> list[dict]:
    """Return a multi-revision list with differing dates and tools."""
    return [
        {
            "xref_offset": 2000,
            "prev_pointer": 1000,
            "metadata": {
                "Author": "John Doe",
                "Creator": "Adobe Acrobat Pro",
                "Producer": "Adobe Acrobat Pro",
                "CreationDate": "2026-03-01 09:00:00",
                "ModDate": "2026-03-08 14:30:00",
            },
        },
        {
            "xref_offset": 1000,
            "prev_pointer": None,
            "metadata": {
                "Author": "John Doe",
                "Creator": "Microsoft Word",
                "Producer": "macOS Quartz PDFContext",
                "CreationDate": "2026-01-15 10:00:00",
                "ModDate": "2026-01-15 10:00:00",
            },
        },
    ]

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_TEXT_PDF = FIXTURES_DIR / "sample-text.pdf"


@pytest.fixture()
def sample_text_pdf() -> Path:
    """Return path to the sample text-based PDF fixture."""
    assert SAMPLE_TEXT_PDF.exists(), f"Fixture not found: {SAMPLE_TEXT_PDF}"
    return SAMPLE_TEXT_PDF
