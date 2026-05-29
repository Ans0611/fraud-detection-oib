"""Tests for metadata_analysis.scorer."""

from metadata_analysis.config import AnalysisConfig
from metadata_analysis.scorer import calculate_score


class TestCalculateScore:
    """Tests for the calculate_score function."""

    def test_clean_document_scores_zero(self, default_analysis_config) -> None:
        metadata = {
            "document_metadata": {
                "author": "John Doe",
                "creator": "Microsoft Word",
                "producer": "Microsoft Word",
                "creation_date": "2026-01-15 10:00:00",
                "modification_date": "2026-01-15 10:00:00",
            }
        }
        rev = {
            "metadata": {
                "Creator": "Microsoft Word",
                "Producer": "Microsoft Word",
                "CreationDate": "2026-01-15 10:00:00",
                "ModDate": "2026-01-15 10:00:00",
            }
        }
        grouped = {("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [rev]}

        score, reasoning = calculate_score(
            metadata, [rev], grouped, default_analysis_config
        )

        assert score == 0.0
        assert reasoning == "No metadata fraud indicators detected."

    def test_suspicious_tool_detected(
        self, suspicious_metadata, single_revision, default_analysis_config
    ) -> None:
        grouped = {
            ("2026-03-01 09:00:00", "2026-03-08 14:30:00"): single_revision,
        }

        score, reasoning = calculate_score(
            suspicious_metadata, single_revision, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "suspicious" in reasoning.lower()

    def test_no_metadata_flag(
        self, empty_metadata, default_analysis_config
    ) -> None:
        revisions = [{"metadata": {}}]
        grouped = {("", ""): revisions}

        score, reasoning = calculate_score(
            empty_metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "No document metadata found" in reasoning

    def test_creator_mismatch_across_revisions(
        self, sample_document_metadata, default_analysis_config
    ) -> None:
        rev1 = {"metadata": {"Creator": "Word", "CreationDate": "2026-01-15"}}
        rev2 = {"metadata": {"Creator": "Acrobat", "CreationDate": "2026-01-15"}}
        revisions = [rev1, rev2]
        grouped = {
            ("2026-01-15", "2026-01-15"): [rev1],
            ("2026-01-15", "2026-01-16"): [rev2],
        }

        score, reasoning = calculate_score(
            sample_document_metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Creator tool differs" in reasoning

    def test_producer_mismatch_across_revisions(
        self, sample_document_metadata, default_analysis_config
    ) -> None:
        rev1 = {"metadata": {"Producer": "Quartz", "CreationDate": "2026-01-15"}}
        rev2 = {"metadata": {"Producer": "Acrobat", "CreationDate": "2026-01-15"}}
        revisions = [rev1, rev2]
        grouped = {
            ("2026-01-15", "2026-01-15"): [rev1],
            ("2026-01-15", "2026-01-16"): [rev2],
        }

        score, reasoning = calculate_score(
            sample_document_metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Producer tool differs" in reasoning

    def test_creator_producer_mismatch_within_doc(
        self, default_analysis_config
    ) -> None:
        metadata = {
            "document_metadata": {
                "author": "Author",
                "creator": "Microsoft Word",
                "producer": "macOS Quartz PDFContext",
                "creation_date": "2026-01-15",
                "modification_date": "2026-01-15",
            }
        }
        revisions = [{"metadata": {"CreationDate": "2026-01-15", "ModDate": "2026-01-15"}}]
        grouped = {("2026-01-15", "2026-01-15"): revisions}

        score, reasoning = calculate_score(
            metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Creator" in reasoning and "differs from Producer" in reasoning

    def test_date_mismatch_within_revision(
        self, sample_document_metadata, default_analysis_config
    ) -> None:
        revisions = [
            {
                "metadata": {
                    "CreationDate": "2026-01-15 10:00:00",
                    "ModDate": "2026-03-08 14:30:00",
                }
            }
        ]
        grouped = {("2026-01-15 10:00:00", "2026-03-08 14:30:00"): revisions}

        score, reasoning = calculate_score(
            sample_document_metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Modification date differs from creation date" in reasoning

    def test_date_mismatch_at_doc_level(self, default_analysis_config) -> None:
        metadata = {
            "document_metadata": {
                "author": "A",
                "creator": "C",
                "producer": "C",
                "creation_date": "2026-01-15",
                "modification_date": "2026-03-08",
            }
        }
        revisions = [{"metadata": {"CreationDate": "2026-01-15", "ModDate": "2026-01-15"}}]
        grouped = {("2026-01-15", "2026-01-15"): revisions}

        score, reasoning = calculate_score(
            metadata, revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Document modification date" in reasoning

    def test_multiple_revisions_flag(
        self, sample_document_metadata, multiple_revisions, default_analysis_config
    ) -> None:
        grouped = {
            ("2026-03-01 09:00:00", "2026-03-08 14:30:00"): [multiple_revisions[0]],
            ("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [multiple_revisions[1]],
        }

        score, reasoning = calculate_score(
            sample_document_metadata, multiple_revisions, grouped, default_analysis_config
        )

        assert score > 0.0
        assert "Multiple document revisions" in reasoning

    def test_time_gap_flag(
        self, sample_document_metadata, default_analysis_config
    ) -> None:
        rev1 = {"metadata": {"CreationDate": "2026-01-15 10:00:00", "ModDate": "2026-01-15 10:00:00"}}
        rev2 = {"metadata": {"CreationDate": "2026-03-01 09:00:00", "ModDate": "2026-03-01 09:00:00"}}
        revisions = [rev1, rev2]
        grouped = {
            ("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [rev1],
            ("2026-03-01 09:00:00", "2026-03-01 09:00:00"): [rev2],
        }

        score, reasoning = calculate_score(
            sample_document_metadata, revisions, grouped, default_analysis_config
        )

        assert "Time gap" in reasoning

    def test_zero_total_weight_returns_zero(self, sample_document_metadata) -> None:
        config = AnalysisConfig(suspicious_tools=[], weights={})
        revisions = [{"metadata": {}}]
        grouped = {("", ""): revisions}

        score, reasoning = calculate_score(
            sample_document_metadata, revisions, grouped, config
        )

        assert score == 0.0
        assert reasoning == "No metadata fraud indicators detected."

    def test_score_bounded_zero_to_one(
        self, suspicious_metadata, multiple_revisions, default_analysis_config
    ) -> None:
        """Even with many flags, score stays in [0, 1]."""
        grouped = {
            ("2026-03-01 09:00:00", "2026-03-08 14:30:00"): [multiple_revisions[0]],
            ("2026-01-15 10:00:00", "2026-01-15 10:00:00"): [multiple_revisions[1]],
        }

        score, _ = calculate_score(
            suspicious_metadata, multiple_revisions, grouped, default_analysis_config
        )

        assert 0.0 <= score <= 1.0

    def test_custom_weights(self, suspicious_metadata) -> None:
        config = AnalysisConfig(
            suspicious_tools=["photoshop"],
            weights={"suspicious_tool": 100},
        )
        revisions = [{"metadata": {"CreationDate": "2026-03-01", "ModDate": "2026-03-01"}}]
        grouped = {("2026-03-01", "2026-03-01"): revisions}

        score, reasoning = calculate_score(
            suspicious_metadata, revisions, grouped, config
        )

        assert score == 1.0
        assert "suspicious" in reasoning.lower()
