"""Tests for the retained vertical-alignment checks in the font_analysis pipeline."""

from __future__ import annotations

from font_analysis.models import BoundingBox, FontMetadata, RegionRole, WordToken
from font_analysis.pipeline import _detect_word_coordinate_alignment_issues


def _word(text: str, *, x: float, y: float, width: float = 24.0, height: float = 12.0) -> WordToken:
    return WordToken(
        text=text,
        bbox=BoundingBox(x=x, y=y, width=width, height=height),
        font=FontMetadata(name="Helvetica", size_pt=12.0),
        region_role=RegionRole.PARAGRAPH,
    )


def test_detect_word_coordinate_alignment_issues_returns_no_findings_for_aligned_words() -> None:
    words = [
        _word("ABC", x=10.0, y=20.0),
        _word("DEF", x=40.0, y=20.1),
        _word("GHI", x=70.0, y=19.9),
    ]

    findings = _detect_word_coordinate_alignment_issues(1, words)

    assert findings == []


def test_detect_word_coordinate_alignment_issues_flags_outlier_word() -> None:
    words = [
        _word("ABC", x=10.0, y=20.0),
        _word("DEF", x=40.0, y=20.0),
        _word("GHI", x=70.0, y=27.0),
    ]

    findings = _detect_word_coordinate_alignment_issues(1, words)

    assert len(findings) == 1
    assert findings[0].code == "word_coordinate_alignment_mismatch"
    assert findings[0].message.startswith("Word 'GHI'")
    assert findings[0].word_bbox == words[2].bbox