"""CLI end-to-end contract tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from font_analysis.cli import _default_annotated_pdf_path, _default_report_dir, _parse_env_line

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_TEXT_PDF = FIXTURES_DIR / "sample-text.pdf"


class TestCLIScoreCommand:
    """Validate the CLI score subcommand output contract."""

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

    def test_score_returns_json(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF), "--format", "json")
        assert result.returncode == 0
        payload = json.loads(result.stdout)
        assert "score" in payload
        assert "risk_level" in payload
        assert "reasoning" in payload
        assert "findings" in payload
        assert "extraction" in payload
        assert "page_contributions" in payload
        assert "annotated_output" in payload

    def test_score_is_numeric(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        payload = json.loads(result.stdout)
        assert isinstance(payload["score"], (int, float))
        assert 0.0 <= payload["score"] <= 1.0

    def test_risk_level_is_valid(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        payload = json.loads(result.stdout)
        assert payload["risk_level"] in ("low", "medium", "high", "unknown")

    def test_page_contributions_present(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        payload = json.loads(result.stdout)
        contributions = payload["page_contributions"]
        assert len(contributions) >= 1
        for pc in contributions:
            assert "page_number" in pc
            assert "score" in pc
            assert "page_type" in pc

    def test_reasoning_contains_fraud_points_and_summary_only(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        payload = json.loads(result.stdout)
        assert payload["reasoning"]
        assert payload["reasoning"][-1].startswith("Summary: ")
        assert not any("Document score" in r for r in payload["reasoning"])

    def test_missing_pdf_returns_error(self) -> None:
        result = self._run_cli("/nonexistent/file.pdf")
        assert result.returncode == 2

    def test_image_mode_without_azure_uses_local_fallback(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "font_analysis", "score", str(SAMPLE_TEXT_PDF), "--page-mode", "image-based"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent),
            env={
                **subprocess.os.environ,
                # Override any .env-loaded credentials with empty values
                "LLM_API_KEY": "",
                "LLM_BASE_URL": "",
                "LLM_MODEL": "",
            },
        )
        assert result.returncode == 0
        payload = json.loads(result.stdout)
        assert payload["extraction"]["raster_extractor"] == "local_vertical_alignment_fallback"
        assert "score" in payload

    def test_help_shows_format_option(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "font_analysis", "score", "--help"],
            capture_output=True,
            text=True,
        )
        assert "--format" in result.stdout

    def test_extraction_metadata_present(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))
        payload = json.loads(result.stdout)
        ext = payload["extraction"]
        assert ext["native_text_extractor"] == "pdfplumber"
        assert ext["raster_failure_policy"] == "fail_closed"
        assert "page_mode_hint" in ext

    def test_score_writes_default_annotated_pdf(self) -> None:
        result = self._run_cli(str(SAMPLE_TEXT_PDF))

        assert result.returncode == 0
        payload = json.loads(result.stdout)
        output_path = Path(payload["annotated_output"])
        assert output_path.exists()
        assert output_path == _default_annotated_pdf_path(SAMPLE_TEXT_PDF)

        output_path.unlink()
        output_path.parent.rmdir()


class TestCLIAnnotateCommand:
    """Validate the CLI annotate subcommand."""

    def _run_annotate(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "font_analysis", "annotate", *args],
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

    def test_annotate_creates_pdf(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        result = self._run_annotate(str(SAMPLE_TEXT_PDF), "-o", str(output))
        assert result.returncode == 0
        assert output.exists()

    def test_annotate_no_json_on_stdout(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        result = self._run_annotate(str(SAMPLE_TEXT_PDF), "-o", str(output))
        assert result.returncode == 0
        assert result.stdout.strip() == ""

    def test_annotate_stderr_confirmation(self, tmp_path: Path) -> None:
        output = tmp_path / "annotated.pdf"
        result = self._run_annotate(str(SAMPLE_TEXT_PDF), "-o", str(output))
        assert "Annotated PDF written to" in result.stderr

    def test_annotate_missing_pdf_returns_error(self) -> None:
        result = self._run_annotate("/nonexistent/file.pdf", "-o", "/tmp/out.pdf")
        assert result.returncode == 2

    def test_annotate_requires_output_flag(self) -> None:
        result = self._run_annotate(str(SAMPLE_TEXT_PDF))
        assert result.returncode != 0


def test_parse_env_line_supports_powershell_syntax() -> None:
    key, value = _parse_env_line('$env:AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT="https://example.cognitiveservices.azure.com/"')

    assert key == "AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT"
    assert value == '"https://example.cognitiveservices.azure.com/"'


def test_default_report_dir_uses_sanitized_document_name() -> None:
    report_dir = _default_report_dir(Path("Final images/Font/Payslip 2_font mismatch_spelling mistake.pdf"))

    assert report_dir.parts[-3:] == ("artifacts", "annotated", "Payslip_2_font_mismatch_spelling_mistake")


def test_default_annotated_pdf_path_uses_report_dir() -> None:
    report_dir = Path("artifacts/annotated/Payslip_2_font_mismatch_spelling_mistake")

    output_path = _default_annotated_pdf_path(
        Path("Final images/Font/Payslip 2_font mismatch_spelling mistake.pdf"),
        report_dir,
    )

    assert output_path == report_dir / "Payslip_2_font_mismatch_spelling_mistake_annotated.pdf"
