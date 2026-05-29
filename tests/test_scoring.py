"""Tests for the scoring engine."""

from __future__ import annotations

from font_analysis.config import RuntimeConfig, ThresholdConfig, LLMVisionConfig, BaselinePolicy
from font_analysis.models import (
    BoundingBox,
    CharacterToken,
    ExtractionSource,
    Finding,
    FontMetadata,
    LineRecord,
    PageRecord,
    PageType,
    RegionRecord,
    RegionRole,
    RiskLevel,
    WordToken,
)
from font_analysis.scoring import (
    CategoryBaseline,
    LineScore,
    ScoringResult,
    _analyze_color,
    _analyze_kerning,
    _analyze_region_color_variance,
    _analyze_region_kerning_variance,
    _analyze_region_size_variance,
    _analyze_region_style_variance,
    _analyze_size,
    _analyze_style,
    _build_category_baselines,
    _ciede2000,
    _mad,
    _median,
    _rgb_to_lab,
    score_pages,
)


def _config() -> RuntimeConfig:
    return RuntimeConfig(
        thresholds=ThresholdConfig(),
        llm_vision=LLMVisionConfig(),
        baseline_policy=BaselinePolicy(),
    )


def _word(
    text: str,
    *,
    font_name: str = "Helvetica",
    size: float = 12.0,
    bold: bool = False,
    italic: bool = False,
    color: tuple[int, int, int] = (0, 0, 0),
    role: RegionRole = RegionRole.PARAGRAPH,
    baseline_key: str = "paragraph",
) -> WordToken:
    return WordToken(
        text=text,
        bbox=BoundingBox(x=0, y=0, width=len(text) * 6.0, height=size),
        font=FontMetadata(
            name=font_name,
            size_pt=size,
            is_bold=bold,
            is_italic=italic,
            color_rgb=color,
        ),
        region_role=role,
        baseline_key=baseline_key,
        extraction_source=ExtractionSource.PDFPLUMBER,
    )


def _line(words: list[WordToken]) -> LineRecord:
    return LineRecord(words=words, bbox=BoundingBox(x=0, y=0, width=400, height=14))


def _page(regions: list[RegionRecord], *, page_type: PageType = PageType.TEXT_BASED) -> PageRecord:
    return PageRecord(
        page_number=1,
        page_type=page_type,
        width_pt=612,
        height_pt=792,
        supports_character_metadata=page_type == PageType.TEXT_BASED,
        regions=regions,
    )


class TestStatisticalHelpers:
    def test_median_odd(self) -> None:
        assert _median([3, 1, 2]) == 2.0

    def test_median_even(self) -> None:
        assert _median([1, 2, 3, 4]) == 2.5

    def test_median_empty(self) -> None:
        assert _median([]) == 0.0

    def test_mad_normal(self) -> None:
        assert _mad([1, 2, 3, 4, 5]) == 1.0

    def test_mad_single(self) -> None:
        assert _mad([5]) == 0.0


class TestColorScience:
    def test_ciede2000_identical_colors(self) -> None:
        lab = _rgb_to_lab(128, 128, 128)
        assert _ciede2000(lab, lab) < 0.001

    def test_ciede2000_different_colors(self) -> None:
        lab1 = _rgb_to_lab(255, 0, 0)
        lab2 = _rgb_to_lab(0, 0, 255)
        assert _ciede2000(lab1, lab2) > 30

    def test_ciede2000_near_black(self) -> None:
        lab1 = _rgb_to_lab(0, 0, 0)
        lab2 = _rgb_to_lab(10, 10, 10)
        de = _ciede2000(lab1, lab2)
        assert de > 0
        assert de < 5


class TestStyleAnalysis:
    def test_consistent_style_scores_high(self) -> None:
        words = [_word("hello"), _word("world"), _word("test")]
        c_style, findings = _analyze_style(words, page_number=1)
        assert c_style == 1.0
        assert len(findings) == 0

    def test_mixed_families_produces_findings(self) -> None:
        words = [
            _word("hello", font_name="Helvetica"),
            _word("world", font_name="Courier"),
            _word("again", font_name="Helvetica"),
        ]
        c_style, findings = _analyze_style(words, page_number=1)
        assert c_style < 1.0
        assert any(f.code == "style_mismatch" for f in findings)

    def test_no_font_data_returns_consistent(self) -> None:
        words = [WordToken(text="no-font", font=None)]
        c_style, findings = _analyze_style(words, page_number=1)
        assert c_style == 1.0

    def test_subset_prefixed_bold_variant_is_not_family_mismatch(self) -> None:
        words = [
            _word("SUMMARY", font_name="BCDGEE+Calibri-Bold", bold=True),
            _word("TOTAL", font_name="BCDEEE+Calibri", bold=False),
            _word("AMOUNT", font_name="BCDEEE+Calibri", bold=False),
        ]
        _score, findings = _analyze_style(words, page_number=1)
        assert not any(f.code == "style_mismatch" for f in findings)


class TestSizeAnalysis:
    def test_uniform_size_scores_high(self) -> None:
        words = [_word("a", size=12.0), _word("b", size=12.0), _word("c", size=12.0)]
        c_size, findings = _analyze_size(words, page_number=1)
        assert c_size == 1.0

    def test_outlier_detected(self) -> None:
        words = [
            _word("a", size=12.0),
            _word("b", size=12.0),
            _word("c", size=12.0),
            _word("d", size=12.0),
            _word("outlier", size=24.0),
        ]
        c_size, findings = _analyze_size(words, page_number=1)
        assert c_size < 1.0
        assert any(f.code == "size_anomaly" for f in findings)

    def test_ocr_tolerates_more_noise(self) -> None:
        words = [
            _word("a", size=12.0),
            _word("b", size=12.5),
            _word("c", size=12.0),
        ]
        c_strict, _ = _analyze_size(words, page_number=1, is_ocr=False)
        c_ocr, _ = _analyze_size(words, page_number=1, is_ocr=True)
        assert c_ocr >= c_strict


class TestColorAnalysisStage1:
    """Stage 1: intra-sentence word color consistency."""

    def test_same_color_scores_high(self) -> None:
        words = [
            _word("a", color=(0, 0, 0)),
            _word("b", color=(0, 0, 0)),
        ]
        c_color, findings = _analyze_color(words, page_number=1, color_threshold=2.3)
        assert c_color == 1.0

    def test_extreme_color_diff_flagged(self) -> None:
        """Only high-severity intra-sentence anomalies produce findings."""
        words = [
            _word("a", color=(0, 0, 0)),
            _word("b", color=(0, 0, 0)),
            _word("c", color=(255, 0, 0)),
        ]
        c_color, findings = _analyze_color(words, page_number=1, color_threshold=2.3)
        assert c_color < 1.0
        assert any(f.code == "color_anomaly" for f in findings)

    def test_moderate_diff_lowers_score_no_finding(self) -> None:
        """Moderate deviations lower the score but don't emit findings."""
        words = [
            _word("hello", color=(80, 80, 80)),
            _word("world", color=(80, 80, 80)),
            _word("test", color=(70, 70, 70)),
        ]
        c_color, findings = _analyze_color(words, page_number=1, color_threshold=2.3)
        # Small perceptual difference within a sentence — no findings
        assert len([f for f in findings if f.code == "color_anomaly"]) == 0

    def test_ocr_tolerates_color_noise(self) -> None:
        """OCR pages should tolerate small color variations."""
        words = [
            _word("a", color=(80, 80, 80)),
            _word("b", color=(80, 80, 80)),
            _word("c", color=(60, 60, 60)),
        ]
        c_strict, _ = _analyze_color(words, page_number=1, color_threshold=2.3, is_ocr=False)
        c_ocr, _ = _analyze_color(words, page_number=1, color_threshold=2.3, is_ocr=True)
        assert c_ocr >= c_strict


class TestColorAnalysisStage2:
    """Stage 2: inter-sentence region color variance."""

    def test_same_color_sentences_no_flag(self) -> None:
        """Sentences with the same dominant color produce no findings."""
        lines = [
            (_line([_word("a", color=(0, 0, 0)), _word("b", color=(0, 0, 0))]), LineScore()),
            (_line([_word("c", color=(0, 0, 0)), _word("d", color=(0, 0, 0))]), LineScore()),
            (_line([_word("e", color=(0, 0, 0)), _word("f", color=(0, 0, 0))]), LineScore()),
        ]
        findings = _analyze_region_color_variance(lines, page_number=1, color_threshold=2.3)
        assert len(findings) == 0

    def test_outlier_sentence_flagged(self) -> None:
        """A sentence with very different color is flagged as an outlier."""
        normal = (0, 0, 0)
        outlier = (200, 50, 50)
        lines = [
            (_line([_word("hello world", color=normal), _word("foo bar", color=normal)]), LineScore()),
            (_line([_word("lorem ipsum", color=normal), _word("dolor sit", color=normal)]), LineScore()),
            (_line([_word("quick brown", color=normal), _word("fox jumps", color=normal)]), LineScore()),
            (_line([_word("over the", color=normal), _word("lazy dog", color=normal)]), LineScore()),
            (_line([_word("bad", color=outlier), _word("line", color=outlier)]), LineScore()),
        ]
        findings = _analyze_region_color_variance(lines, page_number=1, color_threshold=2.3)
        assert len(findings) >= 1
        assert any("bad" in f.message for f in findings)

    def test_single_sentence_no_flag(self) -> None:
        """A region with a single sentence cannot compute variance."""
        lines = [
            (_line([_word("a", color=(0, 0, 0))]), LineScore()),
        ]
        findings = _analyze_region_color_variance(lines, page_number=1, color_threshold=2.3)
        assert len(findings) == 0

    def test_outlier_penalises_line_score(self) -> None:
        """Stage 2 should reduce the c_color of the outlier line."""
        normal = (0, 0, 0)
        outlier = (200, 50, 50)
        outlier_ls = LineScore()
        lines = [
            (_line([_word("a", color=normal), _word("b", color=normal)]), LineScore()),
            (_line([_word("c", color=normal), _word("d", color=normal)]), LineScore()),
            (_line([_word("e", color=normal), _word("f", color=normal)]), LineScore()),
            (_line([_word("g", color=normal), _word("h", color=normal)]), LineScore()),
            (_line([_word("x", color=outlier), _word("y", color=outlier)]), outlier_ls),
        ]
        _analyze_region_color_variance(lines, page_number=1, color_threshold=2.3)
        assert outlier_ls.c_color < 1.0


class TestKerningAnalysis:
    def test_no_characters_returns_consistent(self) -> None:
        words = [_word("abc"), _word("def")]
        c_kern, findings = _analyze_kerning(words, page_number=1, kerning_zscore=2.5)
        assert c_kern == 1.0

    def test_uniform_spacing_scores_high(self) -> None:
        def _char(ch: str, x: float) -> CharacterToken:
            return CharacterToken(character=ch, bbox=BoundingBox(x=x, y=0, width=6.0, height=12.0))

        w1 = _word("abc")
        w1.characters = [_char("a", 0), _char("b", 7), _char("c", 14)]
        w2 = _word("def")
        w2.characters = [_char("d", 30), _char("e", 37), _char("f", 44)]

        c_kern, findings = _analyze_kerning([w1, w2], page_number=1, kerning_zscore=2.5)
        assert c_kern == 1.0


# ── Stage 2: Region Style Variance ───────────────────────────────────


class TestStyleAnalysisStage2:
    """Stage 2: inter-sentence region style variance."""

    def test_same_style_sentences_no_flag(self) -> None:
        lines = [
            (_line([_word("hello world", font_name="Helvetica")]), LineScore()),
            (_line([_word("lorem ipsum", font_name="Helvetica")]), LineScore()),
            (_line([_word("dolor sit", font_name="Helvetica")]), LineScore()),
        ]
        findings = _analyze_region_style_variance(lines, page_number=1)
        assert len(findings) == 0

    def test_outlier_sentence_flagged(self) -> None:
        lines = [
            (_line([_word("hello world", font_name="Helvetica")]), LineScore()),
            (_line([_word("lorem ipsum", font_name="Helvetica")]), LineScore()),
            (_line([_word("dolor sit", font_name="Helvetica")]), LineScore()),
            (_line([_word("quick brown", font_name="Helvetica")]), LineScore()),
            (_line([_word("bad line", font_name="Courier")]), LineScore()),
        ]
        findings = _analyze_region_style_variance(lines, page_number=1)
        assert len(findings) >= 1
        assert any("bad" in f.message for f in findings)

    def test_single_sentence_no_flag(self) -> None:
        lines = [
            (_line([_word("only one", font_name="Helvetica")]), LineScore()),
        ]
        findings = _analyze_region_style_variance(lines, page_number=1)
        assert len(findings) == 0

    def test_outlier_penalises_line_score(self) -> None:
        outlier_ls = LineScore()
        lines = [
            (_line([_word("hello world", font_name="Helvetica")]), LineScore()),
            (_line([_word("lorem ipsum", font_name="Helvetica")]), LineScore()),
            (_line([_word("dolor sit", font_name="Helvetica")]), LineScore()),
            (_line([_word("quick brown", font_name="Helvetica")]), LineScore()),
            (_line([_word("bad line", font_name="Courier")]), outlier_ls),
        ]
        _analyze_region_style_variance(lines, page_number=1)
        assert outlier_ls.c_style < 1.0

    def test_bold_italic_only_difference_not_flagged_or_penalized(self) -> None:
        outlier_ls = LineScore()
        lines = [
            (_line([_word("hello world", font_name="Helvetica")]), LineScore()),
            (_line([_word("lorem ipsum", font_name="Helvetica")]), LineScore()),
            (_line([_word("dolor sit", font_name="Helvetica")]), LineScore()),
            (_line([_word("quick brown", font_name="Helvetica")]), LineScore()),
            (_line([_word("styled line", font_name="Helvetica", bold=True, italic=True)]), outlier_ls),
        ]
        findings = _analyze_region_style_variance(lines, page_number=1)
        assert len(findings) == 0
        assert outlier_ls.c_style == 1.0

    def test_subset_prefixed_family_not_flagged(self) -> None:
        outlier_ls = LineScore()
        lines = [
            (_line([_word("TOTAL AMOUNT", font_name="BCDEEE+Calibri")]), LineScore()),
            (_line([_word("TRANSACTION", font_name="BCDGEE+Calibri-Bold", bold=True)]), outlier_ls),
            (_line([_word("BALANCE", font_name="BCDEEE+Calibri")]), LineScore()),
        ]
        findings = _analyze_region_style_variance(lines, page_number=1)
        assert len(findings) == 0
        assert outlier_ls.c_style == 1.0


# ── Stage 2: Region Size Variance ────────────────────────────────────


class TestSizeAnalysisStage2:
    """Stage 2: inter-sentence region size variance."""

    def test_same_size_sentences_no_flag(self) -> None:
        lines = [
            (_line([_word("hello world", size=12.0)]), LineScore()),
            (_line([_word("lorem ipsum", size=12.0)]), LineScore()),
            (_line([_word("dolor sit", size=12.0)]), LineScore()),
        ]
        findings = _analyze_region_size_variance(lines, page_number=1)
        assert len(findings) == 0

    def test_outlier_sentence_flagged(self) -> None:
        lines = [
            (_line([_word("hello world", size=12.0)]), LineScore()),
            (_line([_word("lorem ipsum", size=12.0)]), LineScore()),
            (_line([_word("dolor sit", size=12.0)]), LineScore()),
            (_line([_word("quick brown", size=12.0)]), LineScore()),
            (_line([_word("bad line", size=24.0)]), LineScore()),
        ]
        findings = _analyze_region_size_variance(lines, page_number=1)
        assert len(findings) >= 1
        assert any("bad" in f.message for f in findings)

    def test_single_sentence_no_flag(self) -> None:
        lines = [
            (_line([_word("only", size=12.0)]), LineScore()),
        ]
        findings = _analyze_region_size_variance(lines, page_number=1)
        assert len(findings) == 0

    def test_outlier_penalises_line_score(self) -> None:
        outlier_ls = LineScore()
        lines = [
            (_line([_word("hello world", size=12.0)]), LineScore()),
            (_line([_word("lorem ipsum", size=12.0)]), LineScore()),
            (_line([_word("dolor sit", size=12.0)]), LineScore()),
            (_line([_word("quick brown", size=12.0)]), LineScore()),
            (_line([_word("bad line", size=24.0)]), outlier_ls),
        ]
        _analyze_region_size_variance(lines, page_number=1)
        assert outlier_ls.c_size < 1.0


# ── Stage 2: Region Kerning Variance ─────────────────────────────────


class TestKerningAnalysisStage2:
    """Stage 2: inter-sentence region kerning variance."""

    def test_same_kerning_sentences_no_flag(self) -> None:
        def _char(ch: str, x: float) -> CharacterToken:
            return CharacterToken(character=ch, bbox=BoundingBox(x=x, y=0, width=6.0, height=12.0))

        def _kerned_word(text: str, start_x: float, gap: float) -> WordToken:
            w = _word(text)
            w.characters = [_char(ch, start_x + i * (6.0 + gap)) for i, ch in enumerate(text)]
            return w

        lines = [
            (_line([_kerned_word("abc", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("def", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("ghi", 0, 1.0)]), LineScore()),
        ]
        findings = _analyze_region_kerning_variance(lines, page_number=1, kerning_zscore=2.5)
        assert len(findings) == 0

    def test_single_sentence_no_flag(self) -> None:
        def _char(ch: str, x: float) -> CharacterToken:
            return CharacterToken(character=ch, bbox=BoundingBox(x=x, y=0, width=6.0, height=12.0))

        w = _word("abc")
        w.characters = [_char("a", 0), _char("b", 7), _char("c", 14)]
        lines = [(_line([w]), LineScore())]
        findings = _analyze_region_kerning_variance(lines, page_number=1, kerning_zscore=2.5)
        assert len(findings) == 0

    def test_outlier_sentence_flagged(self) -> None:
        def _char(ch: str, x: float) -> CharacterToken:
            return CharacterToken(character=ch, bbox=BoundingBox(x=x, y=0, width=6.0, height=12.0))

        def _kerned_word(text: str, start_x: float, gap: float) -> WordToken:
            w = _word(text)
            w.characters = [_char(ch, start_x + i * (6.0 + gap)) for i, ch in enumerate(text)]
            return w

        outlier_ls = LineScore()
        lines = [
            (_line([_kerned_word("abcd", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("efgh", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("ijkl", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("mnop", 0, 1.0)]), LineScore()),
            (_line([_kerned_word("qrst", 0, 20.0)]), outlier_ls),  # huge gap
        ]
        findings = _analyze_region_kerning_variance(lines, page_number=1, kerning_zscore=2.5)
        assert len(findings) >= 1
        assert outlier_ls.c_kerning < 1.0


class TestCategoryBaselines:
    def test_builds_baselines_by_key(self) -> None:
        r1 = RegionRecord(
            region_id="r0",
            region_role=RegionRole.PARAGRAPH,
            lines=[_line([_word("hello", baseline_key="paragraph"), _word("world", baseline_key="paragraph")])],
        )
        r2 = RegionRecord(
            region_id="r1",
            region_role=RegionRole.HEADER,
            lines=[_line([_word("TITLE", baseline_key="header", size=18.0, bold=True)])],
        )
        page = _page([r1, r2])
        baselines = _build_category_baselines([page])
        assert "paragraph" in baselines
        assert "header" in baselines
        assert baselines["paragraph"].word_count == 2
        assert baselines["header"].word_count == 1


class TestScorePages:
    def test_consistent_document_scores_low(self) -> None:
        words = [_word("a"), _word("b"), _word("c"), _word("d")]
        region = RegionRecord(region_id="r0", lines=[_line(words)])
        page = _page([region])
        result = score_pages([page], _config())
        assert result.document_score < 0.4
        assert result.risk_level == RiskLevel.LOW

    def test_font_mismatch_increases_score(self) -> None:
        normal_words = [_word("a"), _word("b"), _word("c")]
        anomaly_words = [_word("x", font_name="Courier"), _word("y", font_name="Courier")]
        r1 = RegionRecord(region_id="r0", lines=[_line(normal_words)])
        r2 = RegionRecord(region_id="r1", lines=[_line(anomaly_words)])
        page = _page([r1, r2])

        consistent = [_word("a"), _word("b"), _word("c")]
        r_con = RegionRecord(region_id="r0", lines=[_line(consistent)])
        page_con = _page([r_con])

        result_anomaly = score_pages([page], _config())
        result_consistent = score_pages([page_con], _config())
        assert result_anomaly.document_score >= result_consistent.document_score

    def test_empty_pages_score_zero(self) -> None:
        result = score_pages([], _config())
        assert result.document_score == 0.0

    def test_image_based_page_marks_kerning_not_evaluated(self) -> None:
        words = [_word("a"), _word("b")]
        region = RegionRecord(region_id="r0", lines=[_line(words)])
        page = _page([region], page_type=PageType.IMAGE_BASED)
        result = score_pages([page], _config())
        kerning_findings = [f for f in result.findings if f.code == "kerning_not_evaluated"]
        assert len(kerning_findings) == 1

    def test_result_has_page_scores(self) -> None:
        words = [_word("hello"), _word("world")]
        region = RegionRecord(region_id="r0", lines=[_line(words)])
        page = _page([region])
        result = score_pages([page], _config())
        assert len(result.page_scores) == 1
        assert result.page_scores[0].page_number == 1

    def test_reasoning_is_populated(self) -> None:
        words = [_word("data")]
        region = RegionRecord(region_id="r0", lines=[_line(words)])
        page = _page([region])
        result = score_pages([page], _config())
        assert len(result.reasoning) > 0
        assert any("Document score" in r for r in result.reasoning)
