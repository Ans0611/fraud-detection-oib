"""Render an annotated debug PDF with bounding boxes, font labels, and anomaly highlights.

Opens the original PDF read-only, copies it into a new document, draws overlays
on the copy, and saves to the requested output path.  The original file is never
mutated.

Requires ``pymupdf`` (dev-only dependency).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pymupdf  # type: ignore[import-untyped]

from font_analysis.models import (
    BoundingBox,
    Finding,
    FontMetadata,
    LineRecord,
    PageContribution,
    PageRecord,
    RegionRecord,
    RegionRole,
    RiskLevel,
    ScoreResponse,
    WordToken,
)

# ── Role → color map (RGB 0-1 floats) ────────────────────────────────

ROLE_COLORS: dict[RegionRole, tuple[float, float, float]] = {
    RegionRole.HEADER: (0.2, 0.4, 0.9),
    RegionRole.LOGO: (0.6, 0.2, 0.8),
    RegionRole.TABLE: (0.1, 0.7, 0.3),
    RegionRole.PARAGRAPH: (0.5, 0.5, 0.5),
    RegionRole.FOOTER: (0.6, 0.3, 0.7),
    RegionRole.CAPTION: (0.2, 0.6, 0.6),
    RegionRole.FORM_LABEL: (0.9, 0.5, 0.1),
    RegionRole.FORM_VALUE: (0.1, 0.6, 0.7),
    RegionRole.LIST_ITEM: (0.4, 0.4, 0.2),
    RegionRole.UNKNOWN: (0.7, 0.7, 0.7),
}

SEVERITY_COLORS: dict[str, tuple[float, float, float]] = {
    "low": (1.0, 0.9, 0.0),
    "medium": (1.0, 0.6, 0.0),
    "high": (1.0, 0.15, 0.15),
}

_LABEL_FONTSIZE = 6.0
_BANNER_HEIGHT = 28.0
_REGION_OPACITY = 0.08
_REGION_BORDER_WIDTH = 1.8
_LINE_BORDER_WIDTH = 0.6
_LINE_COLOR = (0.4, 0.55, 0.75)
_LINE_OPACITY = 0.06
_WORD_BORDER_WIDTH = 0.4
_DOMINANT_COLOR = (0.0, 0.6, 0.3)
_DOMINANT_BORDER_WIDTH = 0.6
_DOMINANT_OPACITY = 0.10
_DOMINANT_LABEL_FONTSIZE = 5.0
_SEVERITY_LABEL_FONTSIZE = 5.0
_SEVERITY_BORDER_WIDTH = 1.0
_SEVERITY_OPACITY = 0.18


# ── Helpers ───────────────────────────────────────────────────────────


def _bbox_to_rect(bbox: BoundingBox) -> pymupdf.Rect:
    """Convert a ``BoundingBox`` (x, y, width, height) to a ``pymupdf.Rect``."""
    return pymupdf.Rect(bbox.x, bbox.y, bbox.x + bbox.width, bbox.y + bbox.height)


def _bbox_to_page_rect(page: pymupdf.Page, bbox: BoundingBox) -> pymupdf.Rect:
    """Map bbox coordinates into the page's drawing coordinate system.

    ADI page polygons are in the visual (rotation-applied) page space, while
    PyMuPDF drawing APIs operate in unrotated page coordinates.
    """
    rect = _bbox_to_rect(bbox)
    if page.rotation:
        return rect * page.derotation_matrix
    return rect


def _draw_bbox_overlay(
    page: pymupdf.Page,
    bbox: BoundingBox,
    *,
    color: tuple[float, float, float],
    width: float,
    fill: tuple[float, float, float] | None = None,
    fill_opacity: float = 0.0,
) -> None:
    """Draw a normalized axis-aligned overlay rectangle for a bbox.

    Azure DI may return rotated polygon corners; rendering the canonical
    x/y/width/height rectangle keeps the debug PDF stable and readable.
    """
    rect = _bbox_to_page_rect(page, bbox)
    page.draw_rect(rect, color=color, fill=fill, fill_opacity=fill_opacity, width=width)


def _dominant_style(
    words: list[WordToken],
) -> tuple[str | None, bool, bool] | None:
    """Return the character-weighted dominant (name, bold, italic) triple."""
    style_counts: Counter[tuple[str | None, bool, bool]] = Counter()
    for w in words:
        if w.font and w.font.name is not None:
            key = (w.font.name, w.font.is_bold or False, w.font.is_italic or False)
            style_counts[key] += len(w.text)
    if not style_counts:
        return None
    return style_counts.most_common(1)[0][0]


def _style_label(style: tuple[str | None, bool, bool]) -> str:
    """Format a style triple as a short human-readable label."""
    parts: list[str] = []
    if style[0]:
        parts.append(style[0])
    if style[1]:
        parts.append("B")
    if style[2]:
        parts.append("I")
    return " ".join(parts) if parts else "unknown"


def _word_matches_style(
    word: WordToken, style: tuple[str | None, bool, bool]
) -> bool:
    """Return True if *word*'s font matches the given style triple."""
    if not word.font or word.font.name is None:
        return False
    return (
        word.font.name == style[0]
        and (word.font.is_bold or False) == style[1]
        and (word.font.is_italic or False) == style[2]
    )


def _build_finding_index(
    page_contributions: list[PageContribution],
) -> dict[int, list[Finding]]:
    """Map page_number → list of findings for fast lookup."""
    index: dict[int, list[Finding]] = {}
    for pc in page_contributions:
        if pc.findings:
            index.setdefault(pc.page_number, []).extend(pc.findings)
    return index


_WORD_RE = re.compile(r"Word '([^']+)'")
_SENTENCE_RE = re.compile(r"Sentence '([^']+)'")
_SEVERITY_RANK: dict[str, int] = {"high": 3, "medium": 2, "low": 1, "info": 0}


def _line_preview(line: LineRecord) -> str:
    """Return a short text preview of a line (mirrors scoring logic)."""
    preview = " ".join(w.text for w in line.words[:4])
    if len(line.words) > 4:
        preview += " ..."
    return preview


def _match_finding_to_word(finding: Finding, word: WordToken) -> bool:
    """Return True if *finding* refers to *word*.

    When the finding carries a ``word_bbox``, match by position
    (exact bbox equality) so duplicate word text on the same page
    does not cause spurious highlights.  Falls back to text-only
    matching for older findings without bbox data.
    """
    if finding.word_bbox is not None and word.bbox is not None:
        return finding.word_bbox == word.bbox
    m = _WORD_RE.search(finding.message)
    return m is not None and m.group(1) == word.text


def _match_finding_to_line(finding: Finding, line: LineRecord) -> bool:
    """Return True if a sentence-level *finding* refers to *line*.

    Sentence-level findings (Stage 2) use ``Sentence '...'`` in their
    message and lack a ``word_bbox``.  This matches by comparing the
    extracted sentence preview against the line's word preview.
    """
    if finding.word_bbox is not None:
        return False
    m = _SENTENCE_RE.search(finding.message)
    if m is None:
        return False
    return m.group(1) == _line_preview(line)


def _severity_color(findings: list[Finding], word: WordToken) -> tuple[float, float, float] | None:
    """Return the highest-severity color for *word*, or ``None`` if clean."""
    best: str | None = None
    for f in findings:
        if _match_finding_to_word(f, word):
            if best is None or _SEVERITY_RANK.get(f.severity, 0) > _SEVERITY_RANK.get(best, 0):
                best = f.severity
    if best is None or best not in SEVERITY_COLORS:
        return None
    return SEVERITY_COLORS[best]


def _line_severity(
    findings: list[Finding], line: LineRecord,
) -> tuple[tuple[float, float, float] | None, list[Finding]]:
    """Return the highest-severity color and matched findings for *line*."""
    best: str | None = None
    matched: list[Finding] = []
    for f in findings:
        if _match_finding_to_line(f, line):
            matched.append(f)
            if best is None or _SEVERITY_RANK.get(f.severity, 0) > _SEVERITY_RANK.get(best, 0):
                best = f.severity
    color = SEVERITY_COLORS.get(best) if best else None  # type: ignore[arg-type]
    return color, matched


def _page_contribution(response: ScoreResponse, page_number: int) -> PageContribution | None:
    for pc in response.page_contributions:
        if pc.page_number == page_number:
            return pc
    return None


# ── Region overlay ────────────────────────────────────────────────────


def _draw_region(page: pymupdf.Page, region: RegionRecord) -> None:
    """Draw a semi-transparent region rectangle with a role label."""
    if region.bbox is None:
        return

    rect = _bbox_to_page_rect(page, region.bbox)
    color = ROLE_COLORS.get(region.region_role, ROLE_COLORS[RegionRole.UNKNOWN])

    # Semi-transparent fill
    _draw_bbox_overlay(
        page,
        region.bbox,
        color=color,
        fill=color,
        fill_opacity=_REGION_OPACITY,
        width=_REGION_BORDER_WIDTH,
    )

    # Role label at top-left corner
    label = f"{region.region_role.value}"
    if region.role_confidence > 0:
        label += f" ({region.role_confidence:.0%})"

    # Append region-dominant font to the label
    all_words = [w for line in region.lines for w in line.words]
    region_style = _dominant_style(all_words)
    if region_style is not None:
        label += f"  dom: {_style_label(region_style)}"

    label_pt = pymupdf.Point(rect.x0 + 1, rect.y0 + _LABEL_FONTSIZE + 1)
    page.insert_text(label_pt, label, fontsize=_LABEL_FONTSIZE, color=color)


# ── Line / sentence overlay ───────────────────────────────────────────


def _draw_line_boxes(
    page: pymupdf.Page,
    region: RegionRecord,
) -> None:
    """Draw a bounding box around each line (sentence level)."""
    for line in region.lines:
        if line.bbox is None:
            continue
        _draw_bbox_overlay(
            page,
            line.bbox,
            color=_LINE_COLOR,
            fill=_LINE_COLOR,
            fill_opacity=_LINE_OPACITY,
            width=_LINE_BORDER_WIDTH,
        )


# ── Word overlay ──────────────────────────────────────────────────────


def _draw_dominant_words(
    page: pymupdf.Page,
    region: RegionRecord,
) -> None:
    """Highlight words that match the per-line dominant style."""
    for line in region.lines:
        if not line.words:
            continue
        style = _dominant_style(line.words)
        if style is None:
            continue
        for word in line.words:
            if word.bbox is None or not _word_matches_style(word, style):
                continue
            _draw_bbox_overlay(
                page,
                word.bbox,
                color=_DOMINANT_COLOR,
                fill=_DOMINANT_COLOR,
                fill_opacity=_DOMINANT_OPACITY,
                width=_DOMINANT_BORDER_WIDTH,
            )
        # Place a small "dominant" tag to the right of the line
        if line.bbox is not None:
            line_rect = _bbox_to_page_rect(page, line.bbox)
            tag_pt = pymupdf.Point(
                line_rect.x1 + 2,
                line_rect.y1 - 1,
            )
            page.insert_text(
                tag_pt,
                f"dom: {_style_label(style)}",
                fontsize=_DOMINANT_LABEL_FONTSIZE,
                color=_DOMINANT_COLOR,
            )


def _draw_flagged_words(
    page: pymupdf.Page,
    region: RegionRecord,
    findings: list[Finding],
) -> None:
    """Draw severity highlights for words matched by findings.

    Handles both word-level findings (Stage 1, matched by bbox/text)
    and sentence-level findings (Stage 2, matched by line preview).
    For sentence-level matches all words on the line are highlighted.
    """
    for line in region.lines:
        line_hit = False
        best_sev: str | None = None
        matched_codes: set[str] = set()

        # Sentence-level findings → highlight every word on the line
        line_color, line_findings = _line_severity(findings, line)
        if line_color is not None:
            line_hit = True
            for lf in line_findings:
                matched_codes.add(lf.code)
                if best_sev is None or _SEVERITY_RANK.get(lf.severity, 0) > _SEVERITY_RANK.get(best_sev, 0):
                    best_sev = lf.severity
            for word in line.words:
                if word.bbox is None:
                    continue
                _draw_bbox_overlay(
                    page,
                    word.bbox,
                    color=line_color,
                    fill=line_color,
                    fill_opacity=_SEVERITY_OPACITY, width=_SEVERITY_BORDER_WIDTH,
                )

        # Word-level findings → highlight individual words
        for word in line.words:
            if word.bbox is None:
                continue
            sev_color = _severity_color(findings, word)
            if sev_color is not None:
                line_hit = True
                _draw_bbox_overlay(
                    page,
                    word.bbox,
                    color=sev_color,
                    fill=sev_color,
                    fill_opacity=0.25,
                    width=_WORD_BORDER_WIDTH,
                )
                # Track for label
                for f in findings:
                    if _match_finding_to_word(f, word):
                        matched_codes.add(f.code)
                        if best_sev is None or _SEVERITY_RANK.get(f.severity, 0) > _SEVERITY_RANK.get(best_sev, 0):
                            best_sev = f.severity

        # Severity label to the left of the line
        if line_hit and line.bbox is not None and best_sev is not None:
            line_rect = _bbox_to_page_rect(page, line.bbox)
            sev_tag = best_sev.upper()
            codes_tag = ", ".join(sorted(matched_codes))
            label = f"{sev_tag}: {codes_tag}"
            label_color = SEVERITY_COLORS.get(best_sev, (0.5, 0.5, 0.5))
            label_pt = pymupdf.Point(
                max(line_rect.x0 - 2, 2),
                line_rect.y1 + _SEVERITY_LABEL_FONTSIZE + 1,
            )
            page.insert_text(
                label_pt, label,
                fontsize=_SEVERITY_LABEL_FONTSIZE, color=label_color,
            )


# ── Font label per line ──────────────────────────────────────────────


def _draw_font_labels(page: pymupdf.Page, region: RegionRecord) -> None:
    """Annotate each line with its dominant font name and size."""
    for line in region.lines:
        if not line.words or line.bbox is None:
            continue
        line_rect = _bbox_to_page_rect(page, line.bbox)

        # Find dominant font from first word with font metadata
        font_label_parts: list[str] = []
        for w in line.words:
            if w.font:
                parts: list[str] = []
                if w.font.name:
                    parts.append(w.font.name)
                if w.font.size_pt is not None:
                    parts.append(f"{w.font.size_pt:.1f}pt")
                if w.font.is_bold:
                    parts.append("B")
                if w.font.is_italic:
                    parts.append("I")
                if parts:
                    font_label_parts.append(" ".join(parts))
                    break  # Use first word's font as the line representative

        if not font_label_parts:
            continue

        label = font_label_parts[0]
        label_pt = pymupdf.Point(
            line_rect.x1 + 2,
            line_rect.y0 + _LABEL_FONTSIZE + 1,
        )
        page.insert_text(label_pt, label, fontsize=_LABEL_FONTSIZE, color=(0.3, 0.3, 0.3))


# ── Page summary banner ──────────────────────────────────────────────


def _draw_page_banner(
    page: pymupdf.Page,
    page_record: PageRecord,
    contribution: PageContribution | None,
) -> None:
    """Draw a semi-transparent banner at the top of the page with score info."""
    width = page.rect.width
    banner_rect = pymupdf.Rect(0, 0, width, _BANNER_HEIGHT)
    page.draw_rect(banner_rect, color=(0, 0, 0), fill=(1, 1, 1), fill_opacity=0.75, width=0)

    parts = [f"Page {page_record.page_number}", f"Type: {page_record.page_type.value}"]
    if contribution is not None:
        parts.append(f"Score: {contribution.score:.3f}")
        parts.append(f"Findings: {len(contribution.findings)}")

    text = "  |  ".join(parts)
    text_pt = pymupdf.Point(4, _BANNER_HEIGHT - 8)
    page.insert_text(text_pt, text, fontsize=8, color=(0.1, 0.1, 0.1))


# ── Document summary page ────────────────────────────────────────────


def _append_summary_page(doc: pymupdf.Document, response: ScoreResponse) -> None:
    """Append a summary page with overall score, risk level, and top findings."""
    page = doc.new_page(width=612, height=792)  # US Letter

    y = 40.0
    page.insert_text(pymupdf.Point(40, y), "Document Score Summary", fontsize=16, color=(0.1, 0.1, 0.1))
    y += 28

    page.insert_text(pymupdf.Point(40, y), f"Score: {response.score:.4f}", fontsize=12, color=(0.1, 0.1, 0.1))
    y += 20
    page.insert_text(pymupdf.Point(40, y), f"Risk Level: {response.risk_level.value}", fontsize=12, color=(0.1, 0.1, 0.1))
    y += 28

    # Reasoning
    page.insert_text(pymupdf.Point(40, y), "Reasoning:", fontsize=11, color=(0.2, 0.2, 0.2))
    y += 16
    for line in response.reasoning:
        if y > 740:
            page = doc.new_page(width=612, height=792)
            y = 40.0
        # Truncate long lines to avoid overflow
        display = line[:120] + "…" if len(line) > 120 else line
        page.insert_text(pymupdf.Point(50, y), f"• {display}", fontsize=8, color=(0.2, 0.2, 0.2))
        y += 12

    y += 12
    page.insert_text(pymupdf.Point(40, y), "Top Findings:", fontsize=11, color=(0.2, 0.2, 0.2))
    y += 16
    for finding in response.findings[:30]:
        if y > 740:
            page = doc.new_page(width=612, height=792)
            y = 40.0
        sev_tag = f"[{finding.severity.upper()}]"
        display = f"{sev_tag} {finding.code}: {finding.message}"
        display = display[:140] + "…" if len(display) > 140 else display
        sev_color = SEVERITY_COLORS.get(finding.severity, (0.3, 0.3, 0.3))
        page.insert_text(pymupdf.Point(50, y), display, fontsize=7, color=sev_color)
        y += 11


# ── Annotation-only banner ────────────────────────────────────────────


def _draw_annotation_banner(
    page: pymupdf.Page,
    page_record: PageRecord,
) -> None:
    """Draw a banner showing page number and type only (no score)."""
    width = page.rect.width
    banner_rect = pymupdf.Rect(0, 0, width, _BANNER_HEIGHT)
    page.draw_rect(banner_rect, color=(0, 0, 0), fill=(1, 1, 1), fill_opacity=0.75, width=0)

    text = f"Page {page_record.page_number}  |  Type: {page_record.page_type.value}"
    text_pt = pymupdf.Point(4, _BANNER_HEIGHT - 8)
    page.insert_text(text_pt, text, fontsize=8, color=(0.1, 0.1, 0.1))


# ── Public API ────────────────────────────────────────────────────────


def render_annotation_pdf(
    pages: list[PageRecord],
    original_pdf: Path,
    output: Path,
) -> None:
    """Create an annotated copy with bounding boxes and font labels only.

    Unlike :func:`render_debug_pdf`, this skips anomaly highlights, score
    banners, and the summary page because no scoring has been performed.
    """
    page_lookup: dict[int, PageRecord] = {pr.page_number: pr for pr in pages}

    src = pymupdf.open(str(original_pdf))
    doc = pymupdf.open()
    doc.insert_pdf(src)
    src.close()

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_number = page_idx + 1

        page_record = page_lookup.get(page_number)
        if page_record is None:
            continue

        _draw_annotation_banner(page, page_record)

        for region in page_record.regions:
            if region.region_role == RegionRole.LOGO:
                continue
            _draw_region(page, region)
            _draw_line_boxes(page, region)
            _draw_dominant_words(page, region)
            _draw_font_labels(page, region)

    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))
    doc.close()


def render_debug_pdf(
    response: ScoreResponse,
    original_pdf: Path,
    output: Path,
) -> None:
    """Create an annotated copy of *original_pdf* at *output*.

    The original file is opened read-only and never modified.  All
    overlays (bounding boxes, font labels, anomaly highlights, score
    banners) are drawn on a fresh copy.
    """
    finding_index = _build_finding_index(response.page_contributions)

    # Build page_number → PageRecord lookup
    page_lookup: dict[int, PageRecord] = {pr.page_number: pr for pr in response.normalized_pages}

    # Open original read-only, copy into a new document
    src = pymupdf.open(str(original_pdf))
    doc = pymupdf.open()
    doc.insert_pdf(src)
    src.close()

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_number = page_idx + 1  # PageRecord is 1-indexed

        page_record = page_lookup.get(page_number)
        if page_record is None:
            continue

        contribution = _page_contribution(response, page_number)
        page_findings = finding_index.get(page_number, [])

        # Draw page banner
        _draw_page_banner(page, page_record, contribution)

        # Draw regions, sentence boxes, dominant style, flagged words, and font labels
        for region in page_record.regions:
            if region.region_role == RegionRole.LOGO:
                continue
            _draw_region(page, region)
            _draw_line_boxes(page, region)
            _draw_dominant_words(page, region)
            _draw_flagged_words(page, region, page_findings)
            _draw_font_labels(page, region)

    # Append document-level summary page
    _append_summary_page(doc, response)

    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))
    doc.close()
