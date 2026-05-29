"""Tests for the debug PDF renderer."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest

from font_analysis.debug_pdf import ROLE_COLORS, render_annotation_pdf, render_debug_pdf
from font_analysis.models import (
    BoundingBox,
    ExtractionMetadata,
    Finding,
    FontMetadata,
    LineRecord,
    PageContribution,
    PageModeHint,
    PageRecord,
    PageType,
    RegionRecord,
    RegionRole,
    RiskLevel,
    ScoreResponse,
    WordToken,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_TEXT_PDF = FIXTURES_DIR / "sample-text.pdf"


def _minimal_response(page_count: int = 1) -> ScoreResponse:
    """Build a synthetic ScoreResponse with basic data for *page_count* pages."""
    pages: list[PageRecord] = []
    contributions: list[PageContribution] = []
    findings: list[Finding] = []

    for i in range(1, page_count + 1):
        word = WordToken(
            text="Hello",
            bbox=BoundingBox(x=72, y=100, width=40, height=12),
            font=FontMetadata(name="Helvetica", size_pt=12.0, is_bold=False, is_italic=False),
            region_role=RegionRole.PARAGRAPH,
        )
        line = LineRecord(
            words=[word],
            bbox=BoundingBox(x=72, y=100, width=200, height=12),
            region_role=RegionRole.PARAGRAPH,
        )
        region = RegionRecord(
            region_id=f"r{i}-1",
            region_role=RegionRole.PARAGRAPH,
            role_confidence=0.9,
            bbox=BoundingBox(x=60, y=80, width=400, height=50),
            lines=[line],
        )
        page = PageRecord(
            page_number=i,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[region],
        )
        pages.append(page)

        finding = Finding(
            code="style_mismatch",
            message=f"Word 'Hello' uses 'Courier' vs dominant 'Helvetica' on page {i}.",
            severity="medium",
            page_number=i,
            region_role=RegionRole.PARAGRAPH,
        )
        findings.append(finding)
        contributions.append(
            PageContribution(page_number=i, page_type=PageType.TEXT_BASED, score=0.35, findings=[finding])
        )

    return ScoreResponse(
        source_file="test.pdf",
        score=0.35,
        risk_level=RiskLevel.MEDIUM,
        reasoning=["Test reasoning line 1", "Test reasoning line 2"],
        extraction=ExtractionMetadata(
            extractor_decision="auto",
            native_text_extractor="pdfplumber",
            raster_extractor="azure_di",
            raster_failure_policy="fail_closed",
            threshold_profile_policy="static_defaults",
            llm_timeout_seconds=0,
            llm_max_retries=0,
            page_mode_hint=PageModeHint.AUTO,
        ),
        page_contributions=contributions,
        normalized_pages=pages,
        findings=findings,
    )


class TestRoleColorMap:
    """Verify the role → color map covers all RegionRole values."""

    def test_all_roles_have_colors(self) -> None:
        for role in RegionRole:
            assert role in ROLE_COLORS, f"Missing color mapping for {role}"


class TestRenderDebugPdf:
    """Unit tests for render_debug_pdf."""

    def test_creates_valid_pdf(self, tmp_path: Path) -> None:
        output = tmp_path / "debug.pdf"
        response = _minimal_response()
        render_debug_pdf(response, SAMPLE_TEXT_PDF, output)

        assert output.exists()
        doc = pymupdf.open(str(output))
        # Original page(s) + 1 summary page
        assert len(doc) >= 2
        doc.close()

    def test_does_not_modify_original(self, tmp_path: Path) -> None:
        original_bytes = SAMPLE_TEXT_PDF.read_bytes()
        output = tmp_path / "debug.pdf"
        render_debug_pdf(_minimal_response(), SAMPLE_TEXT_PDF, output)
        assert SAMPLE_TEXT_PDF.read_bytes() == original_bytes

    def test_summary_page_appended(self, tmp_path: Path) -> None:
        output = tmp_path / "debug.pdf"
        response = _minimal_response()
        render_debug_pdf(response, SAMPLE_TEXT_PDF, output)

        doc = pymupdf.open(str(output))
        last_page = doc[-1]
        text = last_page.get_text()
        assert "Document Score Summary" in text
        assert "Risk Level" in text
        doc.close()

    def test_creates_output_parent_dirs(self, tmp_path: Path) -> None:
        output = tmp_path / "sub" / "deep" / "debug.pdf"
        render_debug_pdf(_minimal_response(), SAMPLE_TEXT_PDF, output)
        assert output.exists()

    def test_page_banner_contains_score(self, tmp_path: Path) -> None:
        output = tmp_path / "debug.pdf"
        response = _minimal_response()
        render_debug_pdf(response, SAMPLE_TEXT_PDF, output)

        doc = pymupdf.open(str(output))
        first_page_text = doc[0].get_text()
        assert "Score:" in first_page_text
        doc.close()


class TestCLIDebugPdfFlag:
    """Integration tests for the --debug-pdf CLI flag."""

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "font_analysis", "score", *args],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent),
            env={
                **subprocess.os.environ,
                "AZURE_OPENAI_ENDPOINT": "",
                "AZURE_OPENAI_API_KEY": "",
                "AZURE_OPENAI_DEPLOYMENT": "",
                "AZURE_OPENAI_DEPLOYMENT_NAME": "",
            },
        )

    def test_debug_pdf_flag_creates_file(self, tmp_path: Path) -> None:
        output = tmp_path / "out.pdf"
        result = self._run_cli(str(SAMPLE_TEXT_PDF), "--debug-pdf", str(output))
        assert result.returncode == 0
        assert output.exists()
        # JSON is still emitted on stdout
        payload = json.loads(result.stdout)
        assert "score" in payload
        assert payload["annotated_output"] == str(output)

    def test_debug_pdf_flag_stderr_message(self, tmp_path: Path) -> None:
        output = tmp_path / "out.pdf"
        result = self._run_cli(str(SAMPLE_TEXT_PDF), "--debug-pdf", str(output))
        assert f"Annotated PDF written to {output}" in result.stderr

    def test_score_without_debug_pdf_still_writes_annotated_output(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        assert result.returncode == 0
        payload = json.loads(result.stdout)
        assert "score" in payload
        assert payload["annotated_output"].endswith("_annotated.pdf")
        assert Path(payload["annotated_output"]).exists()

        output_path = Path(payload["annotated_output"])
        output_path.unlink()
        output_path.parent.rmdir()


class TestRenderAnnotationPdf:
    """Unit tests for render_annotation_pdf (no scoring)."""

    def _minimal_pages(self, page_count: int = 1) -> list[PageRecord]:
        pages: list[PageRecord] = []
        for i in range(1, page_count + 1):
            word = WordToken(
                text="Hello",
                bbox=BoundingBox(x=72, y=100, width=40, height=12),
                font=FontMetadata(name="Helvetica", size_pt=12.0, is_bold=False, is_italic=False),
                region_role=RegionRole.PARAGRAPH,
            )
            line = LineRecord(
                words=[word],
                bbox=BoundingBox(x=72, y=100, width=200, height=12),
                region_role=RegionRole.PARAGRAPH,
            )
            region = RegionRecord(
                region_id=f"r{i}-1",
                region_role=RegionRole.PARAGRAPH,
                role_confidence=0.9,
                bbox=BoundingBox(x=60, y=80, width=400, height=50),
                lines=[line],
            )
            pages.append(
                PageRecord(
                    page_number=i,
                    page_type=PageType.TEXT_BASED,
                    width_pt=612,
                    height_pt=792,
                    regions=[region],
                )
            )
        return pages

    def test_creates_valid_pdf(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        render_annotation_pdf(self._minimal_pages(), SAMPLE_TEXT_PDF, output)
        assert output.exists()

    def test_no_summary_page_appended(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        render_annotation_pdf(self._minimal_pages(), SAMPLE_TEXT_PDF, output)

        src = pymupdf.open(str(SAMPLE_TEXT_PDF))
        original_count = len(src)
        src.close()

        doc = pymupdf.open(str(output))
        assert len(doc) == original_count
        doc.close()

    def test_banner_has_no_score(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        render_annotation_pdf(self._minimal_pages(), SAMPLE_TEXT_PDF, output)

        doc = pymupdf.open(str(output))
        text = doc[0].get_text()
        assert "Page 1" in text
        assert "Score:" not in text
        doc.close()

    def test_does_not_modify_original(self, tmp_path: Path) -> None:
        original_bytes = SAMPLE_TEXT_PDF.read_bytes()
        output = tmp_path / "annotated.pdf"
        render_annotation_pdf(self._minimal_pages(), SAMPLE_TEXT_PDF, output)
        assert SAMPLE_TEXT_PDF.read_bytes() == original_bytes
