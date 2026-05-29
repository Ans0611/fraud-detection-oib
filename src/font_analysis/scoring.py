"""Font anomaly scoring engine with category-aware comparison.

Implements style, size, color, and kerning analyzers that score
per-line consistency and compare against role-specific baselines.
Aggregates line scores into page risk and document suspicion scores.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from font_analysis.config import RuntimeConfig, ThresholdConfig
from font_analysis.models import (
    Finding,
    LineRecord,
    PageRecord,
    PageType,
    RegionRole,
    RiskLevel,
    WordToken,
)

logger = logging.getLogger(__name__)

# ── Research-specified weights ────────────────────────────────────────

W_FAMILY = 0.6
W_WEIGHT = 0.25
W_STYLE = 0.15

W_SCORE_STYLE = 0.35
W_SCORE_SIZE = 0.25
W_SCORE_COLOR = 0.25
W_SCORE_KERNING = 0.15

W_LOCAL = 0.45
W_CATEGORY = 0.35
W_SIBLING = 0.20

W_DENSITY = 0.4
W_MAX_SEVERITY = 0.3
W_CLUSTERING = 0.3

W_DOC_MAX = 0.6
W_DOC_MEAN = 0.4

FORMATTING_TOLERANCE = 0.20
SENTENCE_CONSISTENCY_THRESHOLD = 0.7
HIGH_CONFIDENCE_THRESHOLD = 0.4

# Reliability gate thresholds
RELIABLE_SIBLING_LINES = 5
RELIABLE_SIBLING_TOKENS = 30
PARTIAL_SIBLING_LINES = 2
PARTIAL_SIBLING_TOKENS = 12

# Color thresholds from research
COLOR_RGB_SKIP = 12.0
COLOR_RGB_SKIP_OCR = 20.0
COLOR_RGB_FLAG = 100.0
COLOR_DE_LOW = 2.0
COLOR_DE_MED = 3.5
COLOR_DE_HIGH = 5.0
COLOR_OCR_THRESHOLD_MULTIPLIER = 1.8

# Spatial clustering grid
CLUSTER_GRID_ROWS = 4
CLUSTER_GRID_COLS = 4

_EPS = 1e-9
_SUBSET_PREFIX_RE = re.compile(r"^[A-Z]{6}\+")
_STYLE_NAME_TOKENS = {
    "black",
    "bold",
    "book",
    "demi",
    "demibold",
    "extrabold",
    "heavy",
    "italic",
    "light",
    "medium",
    "oblique",
    "regular",
    "roman",
    "semibold",
    "thin",
}


def _normalize_font_family_name(name: str | None) -> str | None:
    """Return a canonical family name for robust style comparison.

    PDF text extractors often include subset prefixes (e.g. ``ABCDEF+``)
    and style suffixes (e.g. ``-Bold``) in the face name. We strip those
    artefacts so family matching focuses on actual typeface identity.
    """
    if name is None:
        return None

    cleaned = name.strip().strip("\"").strip("'")
    if not cleaned:
        return None

    cleaned = _SUBSET_PREFIX_RE.sub("", cleaned)

    # Keep only the primary PostScript family segment when comma-delimited.
    primary = cleaned.split(",", 1)[0].strip()
    if not primary:
        return None

    # Handle names like "Calibri-Bold" where style is encoded as suffix.
    if "-" in primary:
        family, suffix = primary.rsplit("-", 1)
        if suffix.lower() in _STYLE_NAME_TOKENS and family:
            primary = family

    # Handle names like "Calibri Bold" where style is a trailing token.
    parts = primary.split()
    while parts and parts[-1].lower() in _STYLE_NAME_TOKENS:
        parts.pop()
    normalized = " ".join(parts).strip()

    return normalized or primary


def _style_key_from_font(word: WordToken) -> tuple[str | None, bool, bool] | None:
    """Build normalized style key from a word's font metadata."""
    if not word.font or word.font.name is None:
        return None
    family = _normalize_font_family_name(word.font.name)
    return (family, word.font.is_bold or False, word.font.is_italic or False)


# ── Color Science ─────────────────────────────────────────────────────


def _srgb_to_linear(c: int) -> float:
    """Convert sRGB component [0-255] to linear [0-1]."""
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _rgb_to_xyz(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert sRGB to CIE XYZ (D65 illuminant)."""
    lr = _srgb_to_linear(r)
    lg = _srgb_to_linear(g)
    lb = _srgb_to_linear(b)
    x = 0.4124564 * lr + 0.3575761 * lg + 0.1804375 * lb
    y = 0.2126729 * lr + 0.7151522 * lg + 0.0721750 * lb
    z = 0.0193339 * lr + 0.1191920 * lg + 0.9503041 * lb
    return x, y, z


def _xyz_to_lab(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Convert CIE XYZ to CIELAB (D65 illuminant)."""
    xn, yn, zn = 0.95047, 1.0, 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    fx, fy, fz = f(x / xn), f(y / yn), f(z / zn)
    big_l = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return big_l, a, b


def _rgb_to_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert sRGB to CIELAB."""
    return _xyz_to_lab(*_rgb_to_xyz(r, g, b))


def _ciede2000(
    lab1: tuple[float, float, float],
    lab2: tuple[float, float, float],
) -> float:
    """Compute CIEDE2000 color difference (Sharma et al. 2005)."""
    big_l1, a1, b1 = lab1
    big_l2, a2, b2 = lab2

    c1 = math.sqrt(a1 * a1 + b1 * b1)
    c2 = math.sqrt(a2 * a2 + b2 * b2)
    c_avg = (c1 + c2) / 2.0

    c_avg_7 = c_avg**7
    g = 0.5 * (1.0 - math.sqrt(c_avg_7 / (c_avg_7 + 25.0**7)))

    a1p = a1 * (1.0 + g)
    a2p = a2 * (1.0 + g)

    c1p = math.sqrt(a1p * a1p + b1 * b1)
    c2p = math.sqrt(a2p * a2p + b2 * b2)

    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360

    dl_p = big_l2 - big_l1
    dc_p = c2p - c1p

    if c1p * c2p == 0:
        dh_p = 0.0
    elif abs(h2p - h1p) <= 180:
        dh_p = h2p - h1p
    elif h2p - h1p > 180:
        dh_p = h2p - h1p - 360
    else:
        dh_p = h2p - h1p + 360

    d_hp = 2.0 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh_p / 2.0))

    l_avg_p = (big_l1 + big_l2) / 2.0
    c_avg_p = (c1p + c2p) / 2.0

    if c1p * c2p == 0:
        h_avg_p = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_avg_p = (h1p + h2p) / 2.0
    elif h1p + h2p < 360:
        h_avg_p = (h1p + h2p + 360) / 2.0
    else:
        h_avg_p = (h1p + h2p - 360) / 2.0

    t_val = (
        1.0
        - 0.17 * math.cos(math.radians(h_avg_p - 30))
        + 0.24 * math.cos(math.radians(2 * h_avg_p))
        + 0.32 * math.cos(math.radians(3 * h_avg_p + 6))
        - 0.20 * math.cos(math.radians(4 * h_avg_p - 63))
    )

    sl = 1.0 + 0.015 * (l_avg_p - 50) ** 2 / math.sqrt(20 + (l_avg_p - 50) ** 2)
    sc = 1.0 + 0.045 * c_avg_p
    sh = 1.0 + 0.015 * c_avg_p * t_val

    c_avg_p_7 = c_avg_p**7
    rt = -2.0 * math.sqrt(c_avg_p_7 / (c_avg_p_7 + 25.0**7)) * math.sin(
        math.radians(60.0 * math.exp(-(((h_avg_p - 275) / 25.0) ** 2)))
    )

    return math.sqrt(
        (dl_p / sl) ** 2
        + (dc_p / sc) ** 2
        + (d_hp / sh) ** 2
        + rt * (dc_p / sc) * (d_hp / sh)
    )


def _rgb_euclidean(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
) -> float:
    """Euclidean distance in sRGB space for fast pre-filtering."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))


# ── Statistical Helpers ───────────────────────────────────────────────


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    mid = len(s) // 2
    if len(s) % 2 == 0:
        return (s[mid - 1] + s[mid]) / 2.0
    return s[mid]


def _mad(values: list[float]) -> float:
    """Median Absolute Deviation."""
    if len(values) < 2:
        return 0.0
    med = _median(values)
    return _median([abs(v - med) for v in values])


# ── Category Baseline ─────────────────────────────────────────────────


@dataclass
class CategoryBaseline:
    """Aggregated font statistics for one region-role category."""

    role: str
    dominant_style: tuple[str | None, bool, bool] | None = None
    dominant_style_share: float = 0.0
    median_size: float = 0.0
    size_mad: float = 0.0
    dominant_color: tuple[int, int, int] | None = None
    dominant_color_lab: tuple[float, float, float] | None = None
    word_count: int = 0
    line_count: int = 0


def _build_category_baselines(pages: list[PageRecord]) -> dict[str, CategoryBaseline]:
    """Build per-role baselines from all words across all pages."""
    words_by_key: dict[str, list[WordToken]] = defaultdict(list)
    lines_by_key: Counter[str] = Counter()

    for page in pages:
        for region in page.regions:
            if region.region_role == RegionRole.LOGO:
                continue
            for line in region.lines:
                if line.words:
                    key = line.words[0].baseline_key or "unknown"
                    lines_by_key[key] += 1
                for word in line.words:
                    key = word.baseline_key or "unknown"
                    words_by_key[key].append(word)

    baselines: dict[str, CategoryBaseline] = {}

    for key, words in words_by_key.items():
        baseline = CategoryBaseline(
            role=key,
            word_count=len(words),
            line_count=lines_by_key.get(key, 0),
        )

        # Dominant style by character count
        style_counts: Counter[tuple[str | None, bool, bool]] = Counter()
        for w in words:
            style_key = _style_key_from_font(w)
            if style_key is not None:
                style_counts[style_key] += len(w.text)

        if style_counts:
            dominant, count = style_counts.most_common(1)[0]
            total_chars = sum(style_counts.values())
            baseline.dominant_style = dominant
            baseline.dominant_style_share = count / total_chars if total_chars > 0 else 0

        # Median size and MAD
        sizes = [w.font.size_pt for w in words if w.font and w.font.size_pt is not None]
        if sizes:
            baseline.median_size = _median(sizes)
            baseline.size_mad = _mad(sizes)

        # Dominant color
        color_counts: Counter[tuple[int, int, int]] = Counter()
        for w in words:
            if w.font and w.font.color_rgb is not None:
                color_counts[w.font.color_rgb] += len(w.text)

        if color_counts:
            dominant_color = color_counts.most_common(1)[0][0]
            baseline.dominant_color = dominant_color
            baseline.dominant_color_lab = _rgb_to_lab(*dominant_color)

        baselines[key] = baseline

    return baselines


# ── Line-Level Analyzers (Stage 1: intra-sentence) ───────────────────
# Stage 1 analyzers score word-level consistency within a single line.
# Only extreme deviations produce findings; moderate differences affect
# the numeric score only.  Stage 2 (inter-sentence) analyzers compare
# per-sentence summaries across all sentences in a region and flag
# statistical outliers.


def _sentence_dominant_style(
    words: list[WordToken],
) -> tuple[str | None, bool, bool] | None:
    """Return the character-weighted dominant style triple for a sentence."""
    style_counts: Counter[tuple[str | None, bool, bool]] = Counter()
    for w in words:
        style_key = _style_key_from_font(w)
        if style_key is not None:
            style_counts[style_key] += len(w.text)
    if not style_counts:
        return None
    return style_counts.most_common(1)[0][0]


def _sentence_median_size(words: list[WordToken]) -> float | None:
    """Return the median font size for a sentence, or None if unavailable."""
    sizes = [w.font.size_pt for w in words if w.font and w.font.size_pt is not None]
    if not sizes:
        return None
    return _median(sizes)


def _sentence_mean_kerning(words: list[WordToken]) -> float | None:
    """Return the mean normalised inter-character spacing for a sentence."""
    all_spacings: list[float] = []
    for w in words:
        if not w.characters or len(w.characters) < 2:
            continue
        valid_chars = [c for c in w.characters if c.bbox is not None]
        if len(valid_chars) < 2:
            continue
        widths = [c.bbox.width for c in valid_chars if c.bbox]
        avg_width = sum(widths) / len(widths) if widths else 1.0
        if avg_width < _EPS:
            continue
        for i in range(len(valid_chars) - 1):
            c1 = valid_chars[i]
            c2 = valid_chars[i + 1]
            if c1.bbox and c2.bbox:
                spacing = c2.bbox.x - (c1.bbox.x + c1.bbox.width)
                all_spacings.append(spacing / avg_width)
    if not all_spacings:
        return None
    return sum(all_spacings) / len(all_spacings)


def _analyze_style(
    words: list[WordToken],
    page_number: int,
) -> tuple[float, list[Finding]]:
    """Stage 1: score intra-sentence font style consistency.

    Only font-family mismatches (severity >= 0.5) emit findings.
    Weight/italic-only differences affect the numeric score only.
    """
    findings: list[Finding] = []

    style_counts: Counter[tuple[str | None, bool, bool]] = Counter()
    total_chars = 0
    words_with_font: list[tuple[WordToken, tuple[str | None, bool, bool]]] = []
    for w in words:
        style_key = _style_key_from_font(w)
        if style_key is not None:
            char_count = len(w.text)
            style_counts[style_key] += char_count
            total_chars += char_count
            words_with_font.append((w, style_key))

    if not words_with_font or total_chars == 0:
        return 1.0, findings

    dominant, dominant_count = style_counts.most_common(1)[0]
    dominant_share = dominant_count / total_chars

    total_severity = 0.0
    mismatch_count = 0
    for w, style_key in words_with_font:
        if style_key == dominant:
            continue

        family_mm = 1.0 if style_key[0] != dominant[0] else 0.0
        weight_mm = 1.0 if style_key[1] != dominant[1] else 0.0
        italic_mm = 1.0 if style_key[2] != dominant[2] else 0.0

        severity = W_FAMILY * family_mm + W_WEIGHT * weight_mm + W_STYLE * italic_mm
        total_severity += severity
        mismatch_count += 1

        # Stage 1 only emits findings for font-family mismatches
        if family_mm and severity >= 0.5:
            findings.append(
                Finding(
                    code="style_mismatch",
                    message=(
                        f"Word '{w.text}' uses '{style_key[0]}' vs sentence dominant "
                        f"'{dominant[0]}' on page {page_number}."
                    ),
                    severity="high",
                    page_number=page_number,
                    region_role=w.region_role,
                    word_bbox=w.bbox,
                )
            )

    word_count = len(words_with_font)
    if mismatch_count <= word_count * FORMATTING_TOLERANCE:
        total_severity *= 0.5

    c_style = max(0.0, 1.0 - total_severity / max(word_count, 1))
    return c_style, findings


def _analyze_size(
    words: list[WordToken],
    page_number: int,
    *,
    is_ocr: bool = False,
) -> tuple[float, list[Finding]]:
    """Stage 1: score intra-sentence font size consistency.

    Uses MAD-based outlier detection.  Only extreme deviations
    (severity >= 0.6) emit findings; moderate differences affect
    the numeric score only.
    """
    findings: list[Finding] = []

    sizes: list[tuple[WordToken, float]] = []
    for w in words:
        if w.font and w.font.size_pt is not None:
            sizes.append((w, w.font.size_pt))

    if len(sizes) < 2:
        return 1.0, findings

    size_values = [s for _, s in sizes]
    med = _median(size_values)
    mad_val = _mad(size_values)

    # 1.4826 normalises MAD to the σ-equivalent for normal distributions
    sigma_equiv = 1.4826 * mad_val + _EPS
    threshold = 3.0 * sigma_equiv
    abs_tolerance = 1.0 if is_ocr else 0.5

    total_severity = 0.0
    for w, size in sizes:
        deviation = abs(size - med)
        if deviation > max(threshold, abs_tolerance):
            severity = min(1.0, deviation / (6.0 * sigma_equiv))
            total_severity += severity

            # Stage 1 only emits findings for extreme intra-sentence outliers
            if severity >= 0.6:
                findings.append(
                    Finding(
                        code="size_anomaly",
                        message=(
                            f"Word '{w.text}' at {size:.1f}pt deviates from "
                            f"sentence median {med:.1f}pt on page {page_number}."
                        ),
                        severity="high" if severity > 0.7 else "medium",
                        page_number=page_number,
                        region_role=w.region_role,
                        word_bbox=w.bbox,
                    )
                )

    c_size = max(0.0, 1.0 - total_severity / max(len(sizes), 1))
    return c_size, findings


# ── Two-Stage Color Analysis ─────────────────────────────────────────
# Stage 1 (intra-sentence): score word-level color consistency within
#   a single line.  Only extreme deviations (high severity) produce
#   findings; minor OCR color noise is absorbed into the score only.
# Stage 2 (inter-sentence): compare per-sentence dominant colors
#   across all sentences in a region and flag statistical outliers.


def _sentence_dominant_color(
    words: list[WordToken],
) -> tuple[int, int, int] | None:
    """Return the character-weighted dominant color for a sentence."""
    color_counts: Counter[tuple[int, int, int]] = Counter()
    for w in words:
        if w.font and w.font.color_rgb is not None:
            color_counts[w.font.color_rgb] += len(w.text)
    if not color_counts:
        return None
    return color_counts.most_common(1)[0][0]


def _analyze_color(
    words: list[WordToken],
    page_number: int,
    color_threshold: float,
    *,
    is_ocr: bool = False,
) -> tuple[float, list[Finding]]:
    """Stage 1: score intra-sentence word color consistency.

    Compares each word's color against the sentence dominant.  Only
    extreme deviations (severity >= 0.6) emit a finding; smaller
    differences affect the numeric score only.  For OCR pages the
    thresholds are relaxed.
    """
    findings: list[Finding] = []

    color_words: list[tuple[WordToken, tuple[int, int, int]]] = []
    for w in words:
        if w.font and w.font.color_rgb is not None:
            color_words.append((w, w.font.color_rgb))

    if len(color_words) < 2:
        return 1.0, findings

    color_counts: Counter[tuple[int, int, int]] = Counter()
    for w, color in color_words:
        color_counts[color] += len(w.text)

    dominant_color = color_counts.most_common(1)[0][0]
    dominant_lab = _rgb_to_lab(*dominant_color)

    rgb_skip = COLOR_RGB_SKIP_OCR if is_ocr else COLOR_RGB_SKIP
    effective_threshold = color_threshold * COLOR_OCR_THRESHOLD_MULTIPLIER if is_ocr else color_threshold

    total_severity = 0.0
    for w, color in color_words:
        if color == dominant_color:
            continue

        rgb_dist = _rgb_euclidean(color, dominant_color)
        if rgb_dist < rgb_skip:
            continue

        if rgb_dist > COLOR_RGB_FLAG:
            severity = 1.0
        else:
            word_lab = _rgb_to_lab(*color)
            de = _ciede2000(dominant_lab, word_lab)

            if de < effective_threshold:
                continue
            if de < COLOR_DE_MED:
                severity = 0.3
            elif de < COLOR_DE_HIGH:
                severity = 0.6
            else:
                severity = 0.9

        total_severity += severity

        # Stage 1 only emits findings for high-severity intra-sentence anomalies
        if severity >= 0.6:
            findings.append(
                Finding(
                    code="color_anomaly",
                    message=(
                        f"Word '{w.text}' color {color} differs from "
                        f"sentence dominant {dominant_color} on page {page_number}."
                    ),
                    severity="high" if severity > 0.7 else "medium",
                    page_number=page_number,
                    region_role=w.region_role,
                    word_bbox=w.bbox,
                )
            )

    c_color = max(0.0, 1.0 - total_severity / max(len(color_words), 1))
    return c_color, findings


def _analyze_region_color_variance(
    region_lines: list[tuple[LineRecord, LineScore]],
    page_number: int,
    color_threshold: float,
    *,
    is_ocr: bool = False,
) -> list[Finding]:
    """Stage 2: flag sentences whose color deviates from the region norm.

    Computes the dominant color per sentence, converts to CIELAB,
    measures CIEDE2000 distances from the region dominant, and uses
    MAD-based outlier detection to flag statistical outliers.
    """
    findings: list[Finding] = []

    # Collect per-sentence dominant colors
    sentence_colors: list[tuple[LineRecord, LineScore, tuple[int, int, int]]] = []
    region_color_counts: Counter[tuple[int, int, int]] = Counter()

    for line, ls in region_lines:
        dominant = _sentence_dominant_color(line.words)
        if dominant is not None:
            sentence_colors.append((line, ls, dominant))
            word_count = sum(len(w.text) for w in line.words if w.font and w.font.color_rgb is not None)
            region_color_counts[dominant] += word_count

    if len(sentence_colors) < 2:
        return findings

    region_dominant = region_color_counts.most_common(1)[0][0]
    region_lab = _rgb_to_lab(*region_dominant)

    # Compute per-sentence CIEDE2000 from region dominant
    de_values: list[float] = []
    for _line, _ls, color in sentence_colors:
        if color == region_dominant:
            de_values.append(0.0)
        else:
            sentence_lab = _rgb_to_lab(*color)
            de_values.append(_ciede2000(region_lab, sentence_lab))

    med_de = _median(de_values)
    mad_de = _mad(de_values)
    sigma_equiv = 1.4826 * mad_de + _EPS
    outlier_threshold = max(
        3.0 * sigma_equiv,
        color_threshold * (COLOR_OCR_THRESHOLD_MULTIPLIER if is_ocr else 1.0),
    )

    for (line, ls, color), de in zip(sentence_colors, de_values):
        if de <= outlier_threshold:
            continue

        severity = min(1.0, de / (2.0 * outlier_threshold + _EPS))

        # Penalise the line's color score
        ls.c_color = max(0.0, ls.c_color - severity * 0.5)

        findings.append(
            Finding(
                code="color_anomaly",
                message=(
                    f"Sentence '{_line_preview(line)}' color {color} deviates from "
                    f"region dominant {region_dominant} (dE={de:.1f}) "
                    f"on page {page_number}."
                ),
                severity="high" if severity > 0.7 else ("medium" if severity > 0.4 else "low"),
                page_number=page_number,
                region_role=line.words[0].region_role if line.words else None,
            )
        )

    return findings


def _line_preview(line: LineRecord) -> str:
    """Return a short text preview of a line for finding messages."""
    preview = " ".join(w.text for w in line.words[:4])
    if len(line.words) > 4:
        preview += " ..."
    return preview


def _analyze_region_style_variance(
    region_lines: list[tuple[LineRecord, LineScore]],
    page_number: int,
) -> list[Finding]:
    """Stage 2: flag sentences whose font style deviates from the region norm.

    Computes the dominant style triple per sentence, determines the
    region dominant by character-weighted vote, and flags sentences
    only when the dominant font family differs. Weight/italic-only
    differences are treated as formatting variation, not anomalies.
    """
    findings: list[Finding] = []

    sentence_styles: list[tuple[LineRecord, LineScore, tuple[str | None, bool, bool]]] = []
    region_style_counts: Counter[tuple[str | None, bool, bool]] = Counter()

    for line, ls in region_lines:
        dominant = _sentence_dominant_style(line.words)
        if dominant is not None:
            sentence_styles.append((line, ls, dominant))
            char_count = sum(
                len(w.text) for w in line.words if w.font and w.font.name is not None
            )
            region_style_counts[dominant] += char_count

    if len(sentence_styles) < 2 or not region_style_counts:
        return findings

    region_dominant = region_style_counts.most_common(1)[0][0]

    for line, ls, style in sentence_styles:
        if style == region_dominant:
            continue

        # Region-level style anomalies are restricted to font-family changes.
        # Bold/italic toggles within the same family are treated as non-anomalous.
        family_mm = 1.0 if style[0] != region_dominant[0] else 0.0
        if not family_mm:
            continue

        severity = W_FAMILY

        ls.c_style = max(0.0, ls.c_style - severity * 0.5)

        findings.append(
            Finding(
                code="style_mismatch",
                message=(
                    f"Sentence '{_line_preview(line)}' uses '{style[0]}' "
                    f"vs region dominant '{region_dominant[0]}' "
                    f"on page {page_number}."
                ),
                severity="high",
                page_number=page_number,
                region_role=line.words[0].region_role if line.words else None,
            )
        )

    return findings


def _analyze_region_size_variance(
    region_lines: list[tuple[LineRecord, LineScore]],
    page_number: int,
    *,
    is_ocr: bool = False,
) -> list[Finding]:
    """Stage 2: flag sentences whose median size deviates from the region.

    Computes the median font size per sentence, then uses MAD-based
    outlier detection across all sentences in the region.
    """
    findings: list[Finding] = []

    sentence_sizes: list[tuple[LineRecord, LineScore, float]] = []
    for line, ls in region_lines:
        med_size = _sentence_median_size(line.words)
        if med_size is not None:
            sentence_sizes.append((line, ls, med_size))

    if len(sentence_sizes) < 2:
        return findings

    size_values = [s for _, _, s in sentence_sizes]
    region_median = _median(size_values)
    region_mad = _mad(size_values)
    sigma_equiv = 1.4826 * region_mad + _EPS
    abs_tolerance = 1.0 if is_ocr else 0.5
    outlier_threshold = max(3.0 * sigma_equiv, abs_tolerance)

    for line, ls, med_size in sentence_sizes:
        deviation = abs(med_size - region_median)
        if deviation <= outlier_threshold:
            continue

        severity = min(1.0, deviation / (6.0 * sigma_equiv))

        ls.c_size = max(0.0, ls.c_size - severity * 0.5)

        findings.append(
            Finding(
                code="size_anomaly",
                message=(
                    f"Sentence '{_line_preview(line)}' median {med_size:.1f}pt "
                    f"deviates from region median {region_median:.1f}pt "
                    f"on page {page_number}."
                ),
                severity="high" if severity > 0.7 else ("medium" if severity > 0.4 else "low"),
                page_number=page_number,
                region_role=line.words[0].region_role if line.words else None,
            )
        )

    return findings


def _analyze_region_kerning_variance(
    region_lines: list[tuple[LineRecord, LineScore]],
    page_number: int,
    kerning_zscore: float,
) -> list[Finding]:
    """Stage 2: flag sentences whose mean kerning deviates from the region.

    Computes the mean normalised inter-character spacing per sentence,
    then uses MAD-based outlier detection across all sentences.
    """
    findings: list[Finding] = []

    sentence_kernings: list[tuple[LineRecord, LineScore, float]] = []
    for line, ls in region_lines:
        mean_k = _sentence_mean_kerning(line.words)
        if mean_k is not None:
            sentence_kernings.append((line, ls, mean_k))

    if len(sentence_kernings) < 2:
        return findings

    kern_values = [k for _, _, k in sentence_kernings]
    region_median_k = _median(kern_values)
    region_mad_k = _mad(kern_values)
    sigma_equiv = 1.4826 * region_mad_k + _EPS
    outlier_threshold = kerning_zscore * sigma_equiv

    for line, ls, mean_k in sentence_kernings:
        deviation = abs(mean_k - region_median_k)
        if deviation <= outlier_threshold:
            continue

        severity = min(1.0, deviation / (2.0 * outlier_threshold + _EPS))

        ls.c_kerning = max(0.0, ls.c_kerning - severity * 0.5)

        findings.append(
            Finding(
                code="kerning_anomaly",
                message=(
                    f"Sentence '{_line_preview(line)}' has anomalous spacing "
                    f"vs region norm on page {page_number}."
                ),
                severity="high" if severity > 0.7 else ("medium" if severity > 0.4 else "low"),
                page_number=page_number,
                region_role=line.words[0].region_role if line.words else None,
            )
        )

    return findings


def _analyze_kerning(
    words: list[WordToken],
    page_number: int,
    kerning_zscore: float,
) -> tuple[float, list[Finding]]:
    """Stage 1: score intra-sentence kerning consistency.

    Only extreme deviations (severity >= 0.6) emit findings.
    """
    findings: list[Finding] = []

    word_spacings: list[tuple[WordToken, list[float]]] = []

    for w in words:
        if not w.characters or len(w.characters) < 2:
            continue

        valid_chars = [c for c in w.characters if c.bbox is not None]
        if len(valid_chars) < 2:
            continue

        widths = [c.bbox.width for c in valid_chars if c.bbox]
        avg_width = sum(widths) / len(widths) if widths else 1.0
        if avg_width < _EPS:
            continue

        spacings: list[float] = []
        for i in range(len(valid_chars) - 1):
            c1 = valid_chars[i]
            c2 = valid_chars[i + 1]
            if c1.bbox and c2.bbox:
                spacing = c2.bbox.x - (c1.bbox.x + c1.bbox.width)
                spacings.append(spacing / avg_width)

        if spacings:
            word_spacings.append((w, spacings))

    if not word_spacings:
        return 1.0, findings

    all_spacings = [s for _, sps in word_spacings for s in sps]
    med_spacing = _median(all_spacings)
    mad_spacing = _mad(all_spacings)

    is_mono = any(w.font and w.font.is_monospaced for w, _ in word_spacings)
    threshold_k = 1.5 if is_mono else kerning_zscore
    threshold = threshold_k * (1.4826 * mad_spacing + _EPS)

    total_severity = 0.0
    for w, spacings in word_spacings:
        word_med = _median(spacings)
        deviation = abs(word_med - med_spacing)

        if deviation > threshold:
            severity = min(1.0, deviation / (2.0 * threshold + _EPS))
            total_severity += severity

            # Stage 1 only emits findings for extreme intra-sentence outliers
            if severity >= 0.6:
                findings.append(
                    Finding(
                        code="kerning_anomaly",
                        message=f"Word '{w.text}' has anomalous character spacing on page {page_number}.",
                        severity="high" if severity > 0.7 else "medium",
                        page_number=page_number,
                        region_role=w.region_role,
                        word_bbox=w.bbox,
                    )
                )

    c_kerning = max(0.0, 1.0 - total_severity / max(len(word_spacings), 1))
    return c_kerning, findings


# ── Composite Scoring ─────────────────────────────────────────────────


@dataclass
class LineScore:
    """Per-line consistency scores across all dimensions."""

    c_style: float = 1.0
    c_size: float = 1.0
    c_color: float = 1.0
    c_kerning: float = 1.0
    c_local: float = 1.0
    c_category: float = 1.0
    c_sibling: float = 0.5
    c_final: float = 1.0
    kerning_evaluated: bool = False
    findings: list[Finding] = field(default_factory=list)


def _score_line(
    line: LineRecord,
    page_number: int,
    is_ocr: bool,
    config: ThresholdConfig,
) -> LineScore:
    """Compute local consistency scores for one line."""
    words = line.words
    if not words:
        return LineScore()

    result = LineScore()

    result.c_style, style_f = _analyze_style(words, page_number)
    result.findings.extend(style_f)

    result.c_size, size_f = _analyze_size(words, page_number, is_ocr=is_ocr)
    result.findings.extend(size_f)

    result.c_color, color_f = _analyze_color(words, page_number, config.color_delta_e2000, is_ocr=is_ocr)
    result.findings.extend(color_f)

    has_chars = any(w.characters for w in words)
    if has_chars:
        result.c_kerning, kern_f = _analyze_kerning(words, page_number, config.kerning_zscore)
        result.findings.extend(kern_f)
        result.kerning_evaluated = True

    if result.kerning_evaluated:
        weighted_sum = (
            W_SCORE_STYLE * result.c_style
            + W_SCORE_SIZE * result.c_size
            + W_SCORE_COLOR * result.c_color
            + W_SCORE_KERNING * result.c_kerning
        )
        min_score = min(result.c_style, result.c_size, result.c_color, result.c_kerning)
    else:
        total_w = W_SCORE_STYLE + W_SCORE_SIZE + W_SCORE_COLOR
        weighted_sum = (
            (W_SCORE_STYLE / total_w) * result.c_style
            + (W_SCORE_SIZE / total_w) * result.c_size
            + (W_SCORE_COLOR / total_w) * result.c_color
        )
        min_score = min(result.c_style, result.c_size, result.c_color)

    result.c_local = max(0.0, min(1.0, 0.7 * weighted_sum + 0.3 * min_score))
    return result


def _apply_category_scoring(
    line_scores: list[tuple[LineRecord, LineScore]],
    baselines: dict[str, CategoryBaseline],
    config: ThresholdConfig,
) -> None:
    """Apply category-relative scoring and sibling percentile."""
    lines_by_key: dict[str, list[tuple[LineRecord, LineScore]]] = defaultdict(list)
    for line, score in line_scores:
        key = line.words[0].baseline_key if line.words else "unknown"
        lines_by_key[key].append((line, score))

    for key, group in lines_by_key.items():
        baseline = baselines.get(key)
        if baseline is None:
            for _, score in group:
                score.c_final = score.c_local
            continue

        word_count = baseline.word_count
        line_count = baseline.line_count

        if line_count >= RELIABLE_SIBLING_LINES and word_count >= RELIABLE_SIBLING_TOKENS:
            reliability = "full"
        elif line_count >= PARTIAL_SIBLING_LINES or word_count >= PARTIAL_SIBLING_TOKENS:
            reliability = "partial"
        else:
            reliability = "sparse"

        for line, score in group:
            score.c_category = _compute_category_score(line, baseline)

            if reliability == "partial":
                score.c_category = 0.5 * score.c_category + 0.5 * SENTENCE_CONSISTENCY_THRESHOLD
            elif reliability == "sparse":
                score.c_category = SENTENCE_CONSISTENCY_THRESHOLD

        local_scores = sorted(s.c_local for _, s in group)
        for _, score in group:
            if len(local_scores) <= 1:
                score.c_sibling = 0.5
            else:
                rank = sum(1 for s in local_scores if s < score.c_local)
                score.c_sibling = rank / (len(local_scores) - 1)

        for _, score in group:
            score.c_final = max(
                0.0,
                min(1.0, W_LOCAL * score.c_local + W_CATEGORY * score.c_category + W_SIBLING * score.c_sibling),
            )


def _compute_category_score(line: LineRecord, baseline: CategoryBaseline) -> float:
    """Compare a line against its category baseline."""
    words = line.words
    if not words:
        return 1.0

    scores: list[float] = []
    weights: list[float] = []

    # Style match against category dominant
    if baseline.dominant_style:
        dominant = baseline.dominant_style
        match_chars = 0
        total_chars = 0
        for w in words:
            if w.font and w.font.name is not None:
                char_count = len(w.text)
                total_chars += char_count
                w_style = (w.font.name, w.font.is_bold or False, w.font.is_italic or False)
                if w_style == dominant:
                    match_chars += char_count
        if total_chars > 0:
            scores.append(match_chars / total_chars)
            weights.append(W_SCORE_STYLE)

    # Size deviation from category median
    if baseline.median_size > 0:
        word_sizes = [w.font.size_pt for w in words if w.font and w.font.size_pt is not None]
        if word_sizes:
            line_median = _median(word_sizes)
            size_z = abs(line_median - baseline.median_size) / (1.4826 * baseline.size_mad + _EPS)
            scores.append(max(0.0, 1.0 - size_z / 3.0))
            weights.append(W_SCORE_SIZE)

    # Color deviation from category dominant
    if baseline.dominant_color_lab:
        word_colors = [(w, w.font.color_rgb) for w in words if w.font and w.font.color_rgb is not None]
        if word_colors:
            line_color_counts: Counter[tuple[int, int, int]] = Counter()
            for w, c in word_colors:
                line_color_counts[c] += len(w.text)
            line_dominant = line_color_counts.most_common(1)[0][0]
            line_lab = _rgb_to_lab(*line_dominant)
            de = _ciede2000(baseline.dominant_color_lab, line_lab)
            scores.append(max(0.0, 1.0 - de / COLOR_DE_HIGH))
            weights.append(W_SCORE_COLOR)

    if not scores:
        return 1.0

    total_weight = sum(weights)
    return sum(s * w for s, w in zip(scores, weights)) / total_weight


# ── Page-Level Risk ───────────────────────────────────────────────────


@dataclass
class PageScoreResult:
    """Scoring result for a single page."""

    page_number: int
    page_type: PageType = PageType.TEXT_BASED
    risk_score: float = 0.0
    anomaly_density: float = 0.0
    max_severity: float = 0.0
    clustering_bonus: float = 0.0
    line_scores: list[LineScore] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


def _score_page(
    page: PageRecord,
    baselines: dict[str, CategoryBaseline],
    config: RuntimeConfig,
) -> PageScoreResult:
    """Compute risk score for one page."""
    result = PageScoreResult(page_number=page.page_number, page_type=page.page_type)
    is_ocr = page.page_type in (PageType.IMAGE_BASED, PageType.MIXED)

    all_line_scores: list[tuple[LineRecord, LineScore]] = []
    region_line_scores: list[list[tuple[LineRecord, LineScore]]] = []
    for region in page.regions:
        if region.region_role == RegionRole.LOGO:
            continue
        region_lines: list[tuple[LineRecord, LineScore]] = []
        for line in region.lines:
            ls = _score_line(line, page.page_number, is_ocr, config.thresholds)
            all_line_scores.append((line, ls))
            region_lines.append((line, ls))
            result.line_scores.append(ls)
        region_line_scores.append(region_lines)

    if not all_line_scores:
        return result

    # Stage 2: inter-sentence variance per region (all dimensions)
    for region_lines in region_line_scores:
        result.findings.extend(
            _analyze_region_style_variance(region_lines, page.page_number)
        )
        result.findings.extend(
            _analyze_region_size_variance(
                region_lines, page.page_number, is_ocr=is_ocr
            )
        )
        result.findings.extend(
            _analyze_region_color_variance(
                region_lines,
                page.page_number,
                config.thresholds.color_delta_e2000,
                is_ocr=is_ocr,
            )
        )
        result.findings.extend(
            _analyze_region_kerning_variance(
                region_lines, page.page_number, config.thresholds.kerning_zscore
            )
        )

    _apply_category_scoring(all_line_scores, baselines, config.thresholds)

    for _, ls in all_line_scores:
        result.findings.extend(ls.findings)

    anomalous = [ls for _, ls in all_line_scores if ls.c_final < SENTENCE_CONSISTENCY_THRESHOLD]
    result.anomaly_density = len(anomalous) / max(len(all_line_scores), 1)

    all_finals = [ls.c_final for _, ls in all_line_scores]
    result.max_severity = 1.0 - min(all_finals) if all_finals else 0.0

    anomaly_positions = _collect_anomaly_positions(all_line_scores)
    result.clustering_bonus = _compute_clustering_bonus(
        anomaly_positions,
        page.width_pt or 612.0,
        page.height_pt or 792.0,
    )

    result.risk_score = max(
        0.0,
        min(
            1.0,
            W_DENSITY * result.anomaly_density
            + W_MAX_SEVERITY * result.max_severity
            + W_CLUSTERING * result.clustering_bonus,
        ),
    )

    if is_ocr and not any(ls.kerning_evaluated for ls in result.line_scores):
        result.findings.append(
            Finding(
                code="kerning_not_evaluated",
                message=f"Kerning analysis not available for page {page.page_number} (image-based extraction).",
                severity="info",
                page_number=page.page_number,
            )
        )

    return result


def _collect_anomaly_positions(
    line_scores: list[tuple[LineRecord, LineScore]],
) -> list[tuple[float, float]]:
    """Gather centroid positions of words on anomalous lines."""
    positions: list[tuple[float, float]] = []
    for line, ls in line_scores:
        if ls.c_final >= SENTENCE_CONSISTENCY_THRESHOLD:
            continue
        for word in line.words:
            if word.bbox:
                cx = word.bbox.x + word.bbox.width / 2
                cy = word.bbox.y + word.bbox.height / 2
                positions.append((cx, cy))
    return positions


def _compute_clustering_bonus(
    positions: list[tuple[float, float]],
    page_width: float,
    page_height: float,
) -> float:
    """Compute spatial clustering bonus using grid-based density analysis."""
    if len(positions) < 2:
        return 0.0

    cell_w = page_width / CLUSTER_GRID_COLS if page_width > 0 else 1.0
    cell_h = page_height / CLUSTER_GRID_ROWS if page_height > 0 else 1.0

    grid: Counter[tuple[int, int]] = Counter()
    for x, y in positions:
        col = min(int(x / cell_w), CLUSTER_GRID_COLS - 1)
        row = min(int(y / cell_h), CLUSTER_GRID_ROWS - 1)
        grid[(row, col)] += 1

    if not grid:
        return 0.0

    total = len(positions)
    total_cells = CLUSTER_GRID_ROWS * CLUSTER_GRID_COLS
    expected = total / total_cells

    if expected < _EPS:
        return 0.0

    chi_sq = sum((count - expected) ** 2 / expected for count in grid.values())
    max_chi = total * (total_cells - 1)

    if max_chi < _EPS:
        return 0.0

    return min(1.0, chi_sq / max_chi)


# ── Document-Level Aggregation ────────────────────────────────────────


@dataclass
class ScoringResult:
    """Full scoring result for a document."""

    document_score: float = 0.0
    risk_level: RiskLevel = RiskLevel.LOW
    page_scores: list[PageScoreResult] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    reasoning: list[str] = field(default_factory=list)


def score_pages(pages: list[PageRecord], config: RuntimeConfig) -> ScoringResult:
    """Score all pages and produce a document-level result."""
    result = ScoringResult()

    if not pages:
        result.reasoning.append("No pages to score.")
        return result

    baselines = _build_category_baselines(pages)

    for page in pages:
        page_score = _score_page(page, baselines, config)
        result.page_scores.append(page_score)
        result.findings.extend(page_score.findings)

    page_risks = [ps.risk_score for ps in result.page_scores]
    max_risk = max(page_risks) if page_risks else 0.0
    mean_risk = sum(page_risks) / len(page_risks) if page_risks else 0.0

    result.document_score = max(0.0, min(1.0, W_DOC_MAX * max_risk + W_DOC_MEAN * mean_risk))

    if result.document_score >= config.thresholds.page_risk_high:
        result.risk_level = RiskLevel.HIGH
    elif result.document_score >= config.thresholds.page_risk_medium:
        result.risk_level = RiskLevel.MEDIUM
    else:
        result.risk_level = RiskLevel.LOW

    result.reasoning = _build_scoring_reasoning(result, baselines)
    return result


def _build_scoring_reasoning(
    result: ScoringResult,
    baselines: dict[str, CategoryBaseline],
) -> list[str]:
    """Generate human-readable reasoning from scoring results."""
    reasoning: list[str] = []

    reasoning.append(f"Document score: {result.document_score:.3f} ({result.risk_level.value} risk).")

    for ps in result.page_scores:
        total_lines = len(ps.line_scores)
        anomalous = sum(1 for ls in ps.line_scores if ls.c_final < SENTENCE_CONSISTENCY_THRESHOLD)
        reasoning.append(
            f"Page {ps.page_number}: risk={ps.risk_score:.3f}, "
            f"{anomalous}/{total_lines} anomalous lines, "
            f"density={ps.anomaly_density:.2f}, max_severity={ps.max_severity:.2f}, "
            f"clustering={ps.clustering_bonus:.2f}."
        )

    for key, bl in baselines.items():
        if bl.dominant_style:
            font_name = bl.dominant_style[0] or "unknown"
            reasoning.append(
                f"Category '{key}': dominant font='{font_name}', "
                f"median size={bl.median_size:.1f}pt, "
                f"{bl.line_count} lines, {bl.word_count} words."
            )

    high_findings = [f for f in result.findings if f.severity in ("high", "medium")]
    if high_findings:
        reasoning.append(f"Detected {len(high_findings)} medium/high-severity anomalies.")
        by_code: Counter[str] = Counter()
        for f in high_findings:
            by_code[f.code] += 1
        for code, count in by_code.most_common(5):
            reasoning.append(f"  {code}: {count} occurrence(s).")
    else:
        reasoning.append("No medium or high-severity anomalies detected.")

    kerning_pages = sum(1 for ps in result.page_scores if any(ls.kerning_evaluated for ls in ps.line_scores))
    total_pages = len(result.page_scores)
    if kerning_pages < total_pages:
        reasoning.append(f"Kerning analysis evaluated on {kerning_pages}/{total_pages} page(s).")

    return reasoning
