"""Tests for metadata_analysis.models."""

import pytest
from pydantic import ValidationError

from metadata_analysis.models import (
    MetadataAnalysisResponse,
    MetadataFields,
    RevisionInfo,
)


class TestRevisionInfo:
    """Tests for the RevisionInfo model."""

    def test_minimal_revision(self) -> None:
        rev = RevisionInfo(revision_number=1)
        assert rev.revision_number == 1
        assert rev.author is None
        assert rev.creator is None

    def test_full_revision(self) -> None:
        rev = RevisionInfo(
            revision_number=2,
            author="Jane Doe",
            creator="Word",
            producer="Quartz",
            creation_date="2026-01-01",
            mod_date="2026-01-02",
        )
        assert rev.author == "Jane Doe"
        assert rev.mod_date == "2026-01-02"


class TestMetadataFields:
    """Tests for the MetadataFields model."""

    def test_defaults_to_empty_revisions(self) -> None:
        fields = MetadataFields()
        assert fields.revisions == []

    def test_with_revisions(self) -> None:
        fields = MetadataFields(
            author="A",
            creator="C",
            revisions=[RevisionInfo(revision_number=1)],
        )
        assert len(fields.revisions) == 1


class TestMetadataAnalysisResponse:
    """Tests for the MetadataAnalysisResponse model."""

    def test_valid_response(self) -> None:
        resp = MetadataAnalysisResponse(
            score=0.5,
            metadata_fields=MetadataFields(),
            reasoning="Some reasoning",
        )
        assert resp.score == 0.5
        assert resp.reasoning == "Some reasoning"

    def test_score_zero(self) -> None:
        resp = MetadataAnalysisResponse(
            score=0.0,
            metadata_fields=MetadataFields(),
            reasoning="Clean",
        )
        assert resp.score == 0.0

    def test_score_one(self) -> None:
        resp = MetadataAnalysisResponse(
            score=1.0,
            metadata_fields=MetadataFields(),
            reasoning="Fraud",
        )
        assert resp.score == 1.0

    def test_score_below_zero_raises(self) -> None:
        with pytest.raises(ValidationError):
            MetadataAnalysisResponse(
                score=-0.1,
                metadata_fields=MetadataFields(),
                reasoning="Invalid",
            )

    def test_score_above_one_raises(self) -> None:
        with pytest.raises(ValidationError):
            MetadataAnalysisResponse(
                score=1.1,
                metadata_fields=MetadataFields(),
                reasoning="Invalid",
            )

    def test_model_dump_structure(self) -> None:
        resp = MetadataAnalysisResponse(
            score=0.3,
            metadata_fields=MetadataFields(author="A"),
            reasoning="test",
        )
        dump = resp.model_dump()
        assert "score" in dump
        assert "metadata_fields" in dump
        assert "reasoning" in dump
        assert dump["metadata_fields"]["author"] == "A"
