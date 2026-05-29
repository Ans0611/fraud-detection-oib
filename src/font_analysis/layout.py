"""Region-role classification and category-aware normalization.

Resolves extracted regions into roles such as header, table, paragraph,
footer, caption, form_label, form_value, list_item, or logo using a
combination of Azure DI layout hints and position-based heuristics.
"""

from __future__ import annotations

import logging

from font_analysis.models import (
    BoundingBox,
    LineRecord,
    PageRecord,
    PageType,
    RegionRecord,
    RegionRole,
    WordToken,
)

logger = logging.getLogger(__name__)

# Heuristic thresholds for text-based role classification
_HEADER_TOP_FRACTION = 0.12
_FOOTER_BOTTOM_FRACTION = 0.90
_HEADER_MIN_SIZE_RATIO = 1.3
_LIST_BULLET_PREFIXES = ("•", "-", "–", "—", "◦", "○", "●", "■", "□", "▪")

# Azure DI paragraph role names that map to our enum
_AZURE_ROLE_MAP: dict[str, RegionRole] = {
    "title": RegionRole.HEADER,
    "sectionHeading": RegionRole.HEADER,
    "pageHeader": RegionRole.HEADER,
    "pageFooter": RegionRole.FOOTER,
    "footnote": RegionRole.FOOTER,
    "pageNumber": RegionRole.FOOTER,
}


def classify_regions(pages: list[PageRecord], layout_hints: object | None = None) -> list[PageRecord]:
    """Assign region roles to all pages.

    For text-based pages, uses position heuristics and font-size patterns.
    For image-based and mixed pages, incorporates Azure DI layout hints
    when available.
    """
    for page in pages:
        if page.page_type == PageType.TEXT_BASED:
            _classify_text_page(page)
        elif page.page_type in (PageType.IMAGE_BASED, PageType.MIXED):
            _classify_azure_page(page, layout_hints)
        _assign_grouping_keys(page)
    return pages


def _classify_text_page(page: PageRecord) -> None:
    """Apply geometry-based heuristics to text-based page regions."""
    page_height = page.height_pt or 792.0  # Default letter size
    page_width = page.width_pt or 612.0
    median_size = _median_font_size(page)

    for region in page.regions:
        if region.region_role != RegionRole.UNKNOWN:
            # Already classified (e.g., table from pdfplumber detection)
            if region.role_confidence < 0.5:
                region.role_confidence = 0.5
            continue

        if not region.lines:
            continue

        role, confidence = _classify_body_region(region, page_height, page_width, median_size)
        region.region_role = role
        region.role_confidence = confidence

        # Propagate role to lines and words
        for line in region.lines:
            line.region_role = role
            line.role_confidence = confidence
            for word in line.words:
                word.region_role = role
                word.role_confidence = confidence


def _classify_body_region(
    region: RegionRecord,
    page_height: float,
    page_width: float,
    median_size: float,
) -> tuple[RegionRole, float]:
    """Determine the role of a non-table text region using heuristics."""
    bbox = region.bbox
    if bbox is None:
        return RegionRole.PARAGRAPH, 0.3

    # Top of page with large or bold text → header
    relative_y = bbox.y / page_height if page_height > 0 else 0.5
    if relative_y < _HEADER_TOP_FRACTION:
        avg_size = _average_font_size_in_region(region)
        if avg_size and median_size and avg_size > median_size * _HEADER_MIN_SIZE_RATIO:
            return RegionRole.HEADER, 0.7
        if _has_bold_text(region):
            return RegionRole.HEADER, 0.6
        return RegionRole.HEADER, 0.5

    # Bottom of page → footer
    relative_bottom = (bbox.y + bbox.height) / page_height if page_height > 0 else 0.5
    if relative_bottom > _FOOTER_BOTTOM_FRACTION:
        avg_size = _average_font_size_in_region(region)
        if avg_size and median_size and avg_size < median_size * 0.85:
            return RegionRole.FOOTER, 0.7
        return RegionRole.FOOTER, 0.5

    # Check for list items
    if _looks_like_list(region):
        return RegionRole.LIST_ITEM, 0.6

    # Check for caption-like short text below midpoint
    total_words = sum(len(line.words) for line in region.lines)
    if total_words <= 15 and len(region.lines) <= 2:
        avg_size = _average_font_size_in_region(region)
        if avg_size and median_size and avg_size < median_size * 0.9:
            return RegionRole.CAPTION, 0.4

    return RegionRole.PARAGRAPH, 0.5


def _classify_azure_page(page: PageRecord, layout_hints: object | None) -> None:
    """Apply Azure DI layout hints to classify image-based page regions.

    When layout_hints is provided, uses paragraph roles and table hints from
    Azure DI. Falls back to basic geometry heuristics for unmatched regions.
    """
    if layout_hints is None:
        # No hints available — use basic heuristics
        _classify_text_page(page)
        return

    from font_analysis.extractors.azure_di import AzureLayoutHints

    if not isinstance(layout_hints, AzureLayoutHints):
        _classify_text_page(page)
        return

    hints: AzureLayoutHints = layout_hints
    page_num = page.page_number
    page_height = page.height_pt or 792.0
    page_width = page.width_pt or 612.0
    table_cells = [h for h in hints.table_cells if h.page_number == page_num and h.bbox is not None]

    # Map paragraph roles from Azure DI to our regions
    para_hints = hints.paragraph_roles.get(page_num, [])
    kv_contents = {h.key_content for h in hints.kv_pairs if h.page_number == page_num}
    kv_values = {h.value_content for h in hints.kv_pairs if h.page_number == page_num}

    for region in page.regions:
        if region.region_role != RegionRole.UNKNOWN:
            continue

        role, confidence = _match_azure_hints(region, para_hints, kv_contents, kv_values)
        if role != RegionRole.UNKNOWN:
            region.region_role = role
            region.role_confidence = confidence
        else:
            # Fall back to position heuristics
            median_size = _median_font_size(page)
            role, confidence = _classify_body_region(region, page_height, page_width, median_size)
            region.region_role = role
            region.role_confidence = confidence

        # Propagate to lines and words
        for line in region.lines:
            line.region_role = region.region_role
            line.role_confidence = region.role_confidence
            for word in line.words:
                word.region_role = region.region_role
                word.role_confidence = region.role_confidence

    if table_cells:
        page.regions = _split_regions_by_table_cells(page.regions, table_cells)


def _match_azure_hints(
    region: RegionRecord,
    para_hints: list,
    kv_keys: set[str],
    kv_values: set[str],
) -> tuple[RegionRole, float]:
    """Match a region against Azure DI paragraph roles and KV hints."""
    region_text = _region_text(region)

    # Try paragraph role matching
    for hint in para_hints:
        if hint.content and hint.content in region_text:
            azure_role = _AZURE_ROLE_MAP.get(hint.role or "")
            if azure_role:
                return azure_role, 0.85
            if hint.role == "caption":
                return RegionRole.CAPTION, 0.8

    # Try key-value pair matching
    if kv_keys or kv_values:
        for line in region.lines:
            line_text = " ".join(w.text for w in line.words)
            if line_text in kv_keys:
                return RegionRole.FORM_LABEL, 0.75
            if line_text in kv_values:
                return RegionRole.FORM_VALUE, 0.75

    return RegionRole.UNKNOWN, 0.0


def _assign_grouping_keys(page: PageRecord) -> None:
    """Assign grouping and baseline keys for category-aware scoring.

    ``grouping_key`` identifies the immediate group (region + role)
    for same-group comparisons. ``baseline_key`` identifies the
    document-wide category for cross-region comparisons.
    """
    for region in page.regions:
        role = region.region_role
        for line in region.lines:
            for word in line.words:
                word.grouping_key = f"p{page.page_number}_{region.region_id}"
                word.baseline_key = role.value


def _split_regions_by_table_cells(regions: list[RegionRecord], table_cells: list[object]) -> list[RegionRecord]:
    """Split regions into per-cell table regions while preserving non-table content."""
    new_regions: list[RegionRecord] = []

    for region in regions:
        if not region.lines:
            new_regions.append(region)
            continue

        cell_words: dict[int, list[WordToken]] = {}
        non_table_words: list[WordToken] = []

        for line in region.lines:
            for word in line.words:
                cell_index = _match_table_cell_index(word, table_cells)
                if cell_index is None:
                    non_table_words.append(word)
                    continue
                cell_words.setdefault(cell_index, []).append(word)

        if not cell_words:
            new_regions.append(region)
            continue

        for cell_index, words in sorted(cell_words.items()):
            cell = table_cells[cell_index]
            lines = _cluster_words_into_lines(words)
            table_region = RegionRecord(
                region_id=(
                    f"{region.region_id}_table_{getattr(cell, 'table_index', 0)}"
                    f"_r{getattr(cell, 'row_index', 0)}_c{getattr(cell, 'column_index', 0)}"
                ),
                region_role=RegionRole.TABLE,
                role_confidence=max(region.role_confidence, 0.85),
                bbox=getattr(cell, "bbox", None),
                lines=lines,
            )
            _propagate_region_role(table_region)
            new_regions.append(table_region)

        if non_table_words:
            remainder = RegionRecord(
                region_id=f"{region.region_id}_non_table",
                region_role=region.region_role,
                role_confidence=region.role_confidence,
                bbox=_compute_bbox_from_words(non_table_words),
                lines=_cluster_words_into_lines(non_table_words),
            )
            _propagate_region_role(remainder)
            new_regions.append(remainder)

    return new_regions


def _match_table_cell_index(word: WordToken, table_cells: list[object]) -> int | None:
    if word.bbox is None:
        return None

    cx = word.bbox.x + word.bbox.width / 2
    cy = word.bbox.y + word.bbox.height / 2

    for idx, cell in enumerate(table_cells):
        bbox = getattr(cell, "bbox", None)
        if bbox is None:
            continue
        if bbox.x <= cx <= bbox.x + bbox.width and bbox.y <= cy <= bbox.y + bbox.height:
            return idx
    return None


def _cluster_words_into_lines(words: list[WordToken]) -> list[LineRecord]:
    if not words:
        return []

    sorted_words = sorted(words, key=lambda w: (w.bbox.y if w.bbox else 0.0, w.bbox.x if w.bbox else 0.0))
    lines: list[LineRecord] = []
    current_words: list[WordToken] = [sorted_words[0]]
    current_y = sorted_words[0].bbox.y if sorted_words[0].bbox else 0.0
    current_h = sorted_words[0].bbox.height if sorted_words[0].bbox else 10.0

    for word in sorted_words[1:]:
        wy = word.bbox.y if word.bbox else 0.0
        if abs(wy - current_y) < current_h * 0.5:
            current_words.append(word)
            continue

        lines.append(LineRecord(words=current_words, bbox=_compute_bbox_from_words(current_words)))
        current_words = [word]
        current_y = wy
        current_h = word.bbox.height if word.bbox else 10.0

    lines.append(LineRecord(words=current_words, bbox=_compute_bbox_from_words(current_words)))
    return lines


def _compute_bbox_from_words(words: list[WordToken]) -> BoundingBox | None:
    boxes = [w.bbox for w in words if w.bbox is not None]
    if not boxes:
        return None
    x0 = min(b.x for b in boxes)
    y0 = min(b.y for b in boxes)
    x1 = max(b.x + b.width for b in boxes)
    y1 = max(b.y + b.height for b in boxes)
    return BoundingBox(x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def _propagate_region_role(region: RegionRecord) -> None:
    for line in region.lines:
        line.region_role = region.region_role
        line.role_confidence = region.role_confidence
        for word in line.words:
            word.region_role = region.region_role
            word.role_confidence = region.role_confidence


def _region_text(region: RegionRecord) -> str:
    """Concatenate all word text in a region."""
    parts: list[str] = []
    for line in region.lines:
        parts.extend(w.text for w in line.words)
    return " ".join(parts)


def _median_font_size(page: PageRecord) -> float:
    """Compute the median font size across all words on a page."""
    sizes: list[float] = []
    for region in page.regions:
        for line in region.lines:
            for word in line.words:
                if word.font and word.font.size_pt is not None:
                    sizes.append(word.font.size_pt)
    if not sizes:
        return 12.0  # Reasonable default
    sizes.sort()
    mid = len(sizes) // 2
    if len(sizes) % 2 == 0:
        return (sizes[mid - 1] + sizes[mid]) / 2
    return sizes[mid]


def _average_font_size_in_region(region: RegionRecord) -> float | None:
    """Return the mean font size of words in a region, or None if unavailable."""
    sizes: list[float] = []
    for line in region.lines:
        for word in line.words:
            if word.font and word.font.size_pt is not None:
                sizes.append(word.font.size_pt)
    return sum(sizes) / len(sizes) if sizes else None


def _has_bold_text(region: RegionRecord) -> bool:
    """Return True if any word in the region has bold font metadata."""
    for line in region.lines:
        for word in line.words:
            if word.font and word.font.is_bold:
                return True
    return False


def _looks_like_list(region: RegionRecord) -> bool:
    """Return True if the region looks like a bulleted or numbered list."""
    if not region.lines:
        return False
    bullet_count = 0
    for line in region.lines:
        if line.words:
            first_text = line.words[0].text.strip()
            if any(first_text.startswith(p) for p in _LIST_BULLET_PREFIXES):
                bullet_count += 1
            elif len(first_text) <= 4 and first_text.rstrip(".):").isdigit():
                bullet_count += 1
    return bullet_count >= 2 and bullet_count >= len(region.lines) * 0.5
