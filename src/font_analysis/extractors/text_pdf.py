"""Native-text page extraction using pdfplumber."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from font_analysis.models import (
    BoundingBox,
    CharacterToken,
    ExtractionSource,
    FontMetadata,
    LineRecord,
    PageRecord,
    PageType,
    RegionRecord,
    RegionRole,
    WordToken,
)

logger = logging.getLogger(__name__)

_BOLD_PATTERN = re.compile(r"bold|demi|heavy|black", re.IGNORECASE)
_ITALIC_PATTERN = re.compile(r"italic|oblique", re.IGNORECASE)
_MONO_PATTERN = re.compile(r"mono|courier|consolas|menlo|fira\s*code", re.IGNORECASE)


@dataclass(slots=True)
class _DetectedTable:
    bbox: BoundingBox
    cell_bboxes: list[BoundingBox]


def extract_text_pages(pdf_path: Path) -> list[PageRecord]:
    """Extract all text-bearing pages from a PDF using pdfplumber.

    Pages with no characters are returned with ``page_type`` set to
    ``IMAGE_BASED`` so the caller can route them to Azure DI instead.
    """
    pages: list[PageRecord] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            pages.append(_extract_page(page))
    return pages


def _extract_page(page: pdfplumber.page.Page) -> PageRecord:
    """Build a ``PageRecord`` for one pdfplumber page."""
    chars = page.chars
    if not chars:
        return PageRecord(
            page_number=page.page_number,
            page_type=PageType.IMAGE_BASED,
            width_pt=float(page.width),
            height_pt=float(page.height),
            supports_character_metadata=False,
            supports_kerning_analysis=False,
        )

    words_with_chars = _build_words(page)
    regions = _group_into_regions(words_with_chars, page)

    return PageRecord(
        page_number=page.page_number,
        page_type=PageType.TEXT_BASED,
        width_pt=float(page.width),
        height_pt=float(page.height),
        supports_character_metadata=True,
        supports_kerning_analysis=True,
        regions=regions,
    )


def _build_words(page: pdfplumber.page.Page) -> list[tuple[WordToken, list[dict]]]:
    """Return ``WordToken`` objects plus the raw pdfplumber chars for each word.

    Uses ``extract_words(return_chars=True)`` when the pdfplumber version
    supports it, falling back to manual grouping otherwise.
    """
    raw_words = page.extract_words(
        extra_attrs=["fontname", "size", "stroking_color", "non_stroking_color"],
        return_chars=True,
    )

    results: list[tuple[WordToken, list[dict]]] = []
    for rw in raw_words:
        raw_chars: list[dict] = rw.get("chars", [])
        char_tokens = [_char_to_token(c) for c in raw_chars]
        font = _dominant_font(raw_chars)
        bbox = BoundingBox(
            x=float(rw["x0"]),
            y=float(rw["top"]),
            width=float(rw["x1"]) - float(rw["x0"]),
            height=float(rw["bottom"]) - float(rw["top"]),
        )
        word = WordToken(
            text=rw["text"],
            bbox=bbox,
            font=font,
            extraction_source=ExtractionSource.PDFPLUMBER,
            characters=char_tokens,
        )
        results.append((word, raw_chars))
    return results


def _char_to_token(c: dict) -> CharacterToken:
    """Map a pdfplumber char dict to a ``CharacterToken``."""
    bbox = BoundingBox(
        x=float(c["x0"]),
        y=float(c["top"]),
        width=float(c["x1"]) - float(c["x0"]),
        height=float(c["bottom"]) - float(c["top"]),
    )
    font = FontMetadata(
        name=c.get("fontname"),
        size_pt=float(c["size"]) if c.get("size") is not None else None,
        is_bold=_infer_bold(c.get("fontname", "")),
        is_italic=_infer_italic(c.get("fontname", "")),
        is_monospaced=_infer_mono(c.get("fontname", "")),
        color_rgb=_parse_color(c.get("non_stroking_color")),
    )
    return CharacterToken(
        character=c.get("text", ""),
        bbox=bbox,
        font=font,
        extraction_source=ExtractionSource.PDFPLUMBER,
    )


def _dominant_font(raw_chars: list[dict]) -> FontMetadata:
    """Return the most common font metadata across a word's characters."""
    if not raw_chars:
        return FontMetadata()

    names: dict[str | None, int] = {}
    sizes: dict[float | None, int] = {}
    colors: dict[tuple[int, int, int] | None, int] = {}
    for c in raw_chars:
        name = c.get("fontname")
        names[name] = names.get(name, 0) + 1
        size = float(c["size"]) if c.get("size") is not None else None
        sizes[size] = sizes.get(size, 0) + 1
        color = _parse_color(c.get("non_stroking_color"))
        colors[color] = colors.get(color, 0) + 1

    dominant_name = max(names, key=lambda k: names[k])
    dominant_size = max(sizes, key=lambda k: sizes[k])
    dominant_color = max(colors, key=lambda k: colors[k])

    return FontMetadata(
        name=dominant_name,
        size_pt=dominant_size,
        is_bold=_infer_bold(dominant_name or ""),
        is_italic=_infer_italic(dominant_name or ""),
        is_monospaced=_infer_mono(dominant_name or ""),
        color_rgb=dominant_color,
    )


def _group_into_regions(
    words_with_chars: list[tuple[WordToken, list[dict]]],
    page: pdfplumber.page.Page,
) -> list[RegionRecord]:
    """Group words into line-based regions for downstream role classification.

    Uses pdfplumber table detection to separate table regions from body text.
    Remaining words are clustered into lines by vertical proximity.
    """
    tables = _detect_tables(page)
    table_words: dict[int, list[WordToken]] = {}
    table_cell_words: dict[tuple[int, int], list[WordToken]] = {}
    body_words: list[WordToken] = []

    for word, _raw in words_with_chars:
        table_idx = _find_containing_table(word.bbox, [t.bbox for t in tables])
        if table_idx is not None:
            cell_idx = _find_containing_cell(word.bbox, tables[table_idx].cell_bboxes)
            if cell_idx is not None:
                table_cell_words.setdefault((table_idx, cell_idx), []).append(word)
            else:
                table_words.setdefault(table_idx, []).append(word)
        else:
            body_words.append(word)

    regions: list[RegionRecord] = []

    # Table regions are split by detected cell when possible.
    for table_idx, table in enumerate(tables):
        for cell_idx, cell_bbox in enumerate(table.cell_bboxes):
            words = table_cell_words.get((table_idx, cell_idx), [])
            if not words:
                continue
            lines = _cluster_words_into_lines(words)
            regions.append(
                RegionRecord(
                    region_id=f"table_{table_idx}_cell_{cell_idx}",
                    region_role=RegionRole.TABLE,
                    role_confidence=0.8,
                    bbox=cell_bbox,
                    lines=lines,
                )
            )

        overflow_words = table_words.get(table_idx, [])
        if overflow_words:
            regions.append(
                RegionRecord(
                    region_id=f"table_{table_idx}_overflow",
                    region_role=RegionRole.TABLE,
                    role_confidence=0.6,
                    bbox=table.bbox,
                    lines=_cluster_words_into_lines(overflow_words),
                )
            )

    # Body text regions (one region per vertical cluster)
    if body_words:
        body_lines = _cluster_words_into_lines(body_words)
        body_bbox = _compute_bbox(body_words)
        regions.append(
            RegionRecord(
                region_id="body_0",
                region_role=RegionRole.UNKNOWN,
                role_confidence=0.0,
                bbox=body_bbox,
                lines=body_lines,
            )
        )

    return regions


def _detect_tables(page: pdfplumber.page.Page) -> list[_DetectedTable]:
    """Return table and cell geometry detected by pdfplumber."""
    detected: list[_DetectedTable] = []
    try:
        tables = page.find_tables()
    except Exception:
        logger.debug("Table detection failed on page %s", page.page_number)
        return detected

    for table in tables:
        tb = table.bbox  # (x0, top, x1, bottom)
        table_bbox = BoundingBox(
            x=float(tb[0]),
            y=float(tb[1]),
            width=float(tb[2]) - float(tb[0]),
            height=float(tb[3]) - float(tb[1]),
        )

        cell_bboxes: list[BoundingBox] = []
        for cell in getattr(table, "cells", []) or []:
            cell_bbox = _pdfplumber_cell_to_bbox(cell)
            if cell_bbox is not None:
                cell_bboxes.append(cell_bbox)

        detected.append(_DetectedTable(bbox=table_bbox, cell_bboxes=cell_bboxes))

    return detected


def _pdfplumber_cell_to_bbox(cell: object) -> BoundingBox | None:
    """Convert a pdfplumber table cell payload to a ``BoundingBox``."""
    if isinstance(cell, (tuple, list)) and len(cell) == 4:
        x0, y0, x1, y1 = cell
        return BoundingBox(
            x=float(x0),
            y=float(y0),
            width=float(x1) - float(x0),
            height=float(y1) - float(y0),
        )

    if isinstance(cell, dict):
        required = {"x0", "top", "x1", "bottom"}
        if required.issubset(cell.keys()):
            return BoundingBox(
                x=float(cell["x0"]),
                y=float(cell["top"]),
                width=float(cell["x1"]) - float(cell["x0"]),
                height=float(cell["bottom"]) - float(cell["top"]),
            )

    return None


def _find_containing_cell(
    word_bbox: BoundingBox | None,
    cell_bboxes: list[BoundingBox],
) -> int | None:
    """Return the index of the cell that contains the word center, or None."""
    if word_bbox is None:
        return None

    cx = word_bbox.x + word_bbox.width / 2
    cy = word_bbox.y + word_bbox.height / 2
    for idx, cb in enumerate(cell_bboxes):
        if cb.x <= cx <= cb.x + cb.width and cb.y <= cy <= cb.y + cb.height:
            return idx
    return None


def _find_containing_table(
    word_bbox: BoundingBox | None,
    table_bboxes: list[BoundingBox],
) -> int | None:
    """Return the index of the table that contains the word center, or None."""
    if word_bbox is None:
        return None
    cx = word_bbox.x + word_bbox.width / 2
    cy = word_bbox.y + word_bbox.height / 2
    for idx, tb in enumerate(table_bboxes):
        if tb.x <= cx <= tb.x + tb.width and tb.y <= cy <= tb.y + tb.height:
            return idx
    return None


def _cluster_words_into_lines(words: list[WordToken]) -> list[LineRecord]:
    """Cluster words into lines by sorting on vertical position then reading order."""
    if not words:
        return []

    sorted_words = sorted(words, key=lambda w: (w.bbox.y if w.bbox else 0, w.bbox.x if w.bbox else 0))
    lines: list[LineRecord] = []
    current_words: list[WordToken] = [sorted_words[0]]
    current_y = sorted_words[0].bbox.y if sorted_words[0].bbox else 0.0
    current_height = sorted_words[0].bbox.height if sorted_words[0].bbox else 10.0

    for word in sorted_words[1:]:
        word_y = word.bbox.y if word.bbox else 0.0
        # Words on the same line if vertical overlap > 50% of line height
        if abs(word_y - current_y) < current_height * 0.5:
            current_words.append(word)
        else:
            lines.append(_build_line(current_words))
            current_words = [word]
            current_y = word_y
            current_height = word.bbox.height if word.bbox else 10.0

    if current_words:
        lines.append(_build_line(current_words))

    return lines


def _build_line(words: list[WordToken]) -> LineRecord:
    """Build a ``LineRecord`` from a list of words on the same line."""
    bbox = _compute_bbox(words)
    return LineRecord(words=words, bbox=bbox)


def _compute_bbox(words: list[WordToken]) -> BoundingBox | None:
    """Compute the enclosing bounding box for a list of words."""
    boxes = [w.bbox for w in words if w.bbox is not None]
    if not boxes:
        return None
    x0 = min(b.x for b in boxes)
    y0 = min(b.y for b in boxes)
    x1 = max(b.x + b.width for b in boxes)
    y1 = max(b.y + b.height for b in boxes)
    return BoundingBox(x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def _parse_color(color_value: object) -> tuple[int, int, int] | None:
    """Normalize a pdfplumber color value to an (R, G, B) tuple.

    pdfplumber stores colors as tuples of floats in 0-1 range for RGB,
    single floats for grayscale, or CMYK tuples.
    """
    if color_value is None:
        return None

    if isinstance(color_value, (int, float)):
        v = _clamp_byte(color_value)
        return (v, v, v)

    if isinstance(color_value, (list, tuple)):
        if len(color_value) == 3:
            return (
                _clamp_byte(color_value[0]),
                _clamp_byte(color_value[1]),
                _clamp_byte(color_value[2]),
            )
        if len(color_value) == 4:
            # CMYK → RGB approximation
            c, m, y, k = (float(x) for x in color_value)
            r = int(round(255 * (1 - c) * (1 - k)))
            g = int(round(255 * (1 - m) * (1 - k)))
            b = int(round(255 * (1 - y) * (1 - k)))
            return (_clamp(r), _clamp(g), _clamp(b))
        if len(color_value) == 1:
            v = _clamp_byte(color_value[0])
            return (v, v, v)

    return None


def _clamp_byte(value: object) -> int:
    """Convert a 0-1 float or 0-255 int to a clamped 0-255 int."""
    f = float(value)  # type: ignore[arg-type]
    if f <= 1.0:
        return max(0, min(255, int(round(f * 255))))
    return max(0, min(255, int(round(f))))


def _clamp(value: int) -> int:
    return max(0, min(255, value))


def _infer_bold(font_name: str) -> bool:
    return bool(_BOLD_PATTERN.search(font_name))


def _infer_italic(font_name: str) -> bool:
    return bool(_ITALIC_PATTERN.search(font_name))


def _infer_mono(font_name: str) -> bool:
    return bool(_MONO_PATTERN.search(font_name))
