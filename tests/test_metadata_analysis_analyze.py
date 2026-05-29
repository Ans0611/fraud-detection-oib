"""Tests for the top-level analyze_pdf_metadata entry point."""

from unittest.mock import patch

from metadata_analysis import analyze_pdf_metadata
from metadata_analysis.config import AnalysisConfig
from metadata_analysis.models import MetadataAnalysisResponse


class TestAnalyzePdfMetadata:
    """Integration tests for analyze_pdf_metadata with mocked I/O."""

    def _mock_metadata(self) -> dict:
        return {
            "document_metadata": {
                "author": "Test Author",
                "creator": "Microsoft Word",
                "producer": "macOS Quartz PDFContext",
                "creation_date": "2026-01-15 10:00:00",
                "modification_date": "2026-01-15 10:00:00",
            },
            "structure_metadata": {},
            "xmp_metadata": {},
            "page_metadata": [],
            "font_metadata": [],
            "image_metadata": [],
            "annotation_metadata": [],
        }

    def _mock_revisions(self) -> tuple[list[dict], dict]:
        rev = {
            "xref_offset": 1000,
            "prev_pointer": None,
            "metadata": {
                "Author": "Test Author",
                "Creator": "Microsoft Word",
                "Producer": "macOS Quartz PDFContext",
                "CreationDate": "2026-01-15 10:00:00",
                "ModDate": "2026-01-15 10:00:00",
            },
        }
        grouped = {("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [rev]}
        return [rev], grouped

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_returns_response_model(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf")

        assert isinstance(result, MetadataAnalysisResponse)
        assert 0.0 <= result.score <= 1.0

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_clean_doc_score_low(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf")

        # creator != producer triggers creator_producer_mismatch only
        assert result.score < 0.5

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_custom_config_accepted(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        config = AnalysisConfig(
            suspicious_tools=["microsoft word"],
            weights={"suspicious_tool": 100},
        )
        result = analyze_pdf_metadata("dummy.pdf", config=config)

        assert result.score == 1.0

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_metadata_fields_populated(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf")

        assert result.metadata_fields.author == "Test Author"
        assert result.metadata_fields.creator == "Microsoft Word"
        assert result.metadata_fields.producer == "macOS Quartz PDFContext"

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_revisions_populated(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf")

        assert len(result.metadata_fields.revisions) == 1
        assert result.metadata_fields.revisions[0].revision_number == 1
        assert result.metadata_fields.revisions[0].author == "Test Author"

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_suspicious_origin_high_score(self, mock_extract, mock_revisions) -> None:
        meta = self._mock_metadata()
        meta["document_metadata"]["creator"] = "Adobe Photoshop CC 2024"
        meta["document_metadata"]["producer"] = "Adobe Photoshop CC 2024"
        mock_extract.return_value = meta

        rev = {
            "xref_offset": 2000,
            "prev_pointer": 1000,
            "metadata": {
                "Creator": "Adobe Photoshop CC 2024",
                "Producer": "Adobe Photoshop CC 2024",
                "CreationDate": "2026-03-01 09:00:00",
                "ModDate": "2026-03-08 14:30:00",
            },
        }
        rev2 = {
            "xref_offset": 1000,
            "prev_pointer": None,
            "metadata": {
                "Creator": "Microsoft Word",
                "Producer": "macOS Quartz",
                "CreationDate": "2026-01-15 10:00:00",
                "ModDate": "2026-01-15 10:00:00",
            },
        }
        grouped = {
            ("2026-03-01 09:00:00", "2026-03-08 14:30:00"): [rev],
            ("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [rev2],
        }
        mock_revisions.return_value = ([rev, rev2], grouped)

        result = analyze_pdf_metadata("suspicious.pdf")

        assert result.score > 0.5

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_default_config_when_none(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf", config=None)

        assert isinstance(result, MetadataAnalysisResponse)

    @patch("metadata_analysis.get_pdf_revision_metadata")
    @patch("metadata_analysis.extract_metadata")
    def test_model_dump_serializable(self, mock_extract, mock_revisions) -> None:
        mock_extract.return_value = self._mock_metadata()
        mock_revisions.return_value = self._mock_revisions()

        result = analyze_pdf_metadata("dummy.pdf")
        dump = result.model_dump()

        assert isinstance(dump, dict)
        assert isinstance(dump["score"], float)
        assert isinstance(dump["reasoning"], str)
