"""Tests for region-role classification and category-baseline grouping."""

from __future__ import annotations

from font_analysis.extractors.azure_di import AzureLayoutHints, _TableCellHint
from font_analysis.layout import classify_regions
from font_analysis.models import (
    BoundingBox,
    FontMetadata,
    LineRecord,
    PageRecord,
    PageType,
    RegionRecord,
    RegionRole,
    WordToken,
)


def _word(text: str, *, x: float = 0, y: float = 0, size: float = 12.0, font_name: str = "Helvetica") -> WordToken:
    return WordToken(
        text=text,
        bbox=BoundingBox(x=x, y=y, width=len(text) * 6.0, height=size),
        font=FontMetadata(name=font_name, size_pt=size, is_bold=False, is_italic=False),
    )


def _line(words: list[WordToken], *, y: float = 0) -> LineRecord:
    bbox = BoundingBox(x=0, y=y, width=400, height=14)
    return LineRecord(words=words, bbox=bbox)


def _region(region_id: str, lines: list[LineRecord], *, y: float = 0, height: float = 14) -> RegionRecord:
    bbox = BoundingBox(x=0, y=y, width=400, height=height)
    return RegionRecord(region_id=region_id, lines=lines, bbox=bbox)


class TestClassifyTextPage:
    """Region-role classification for text-based pages."""

    def test_top_region_classified_as_header(self) -> None:
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[
                _region(
                    "r0",
                    [_line([_word("PAYSLIP", size=20.0, font_name="Helvetica-Bold")], y=20)],
                    y=20,
                    height=24,
                ),
            ],
        )
        result = classify_regions([page])
        assert result[0].regions[0].region_role == RegionRole.HEADER

    def test_bottom_region_classified_as_footer(self) -> None:
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[
                _region(
                    "r0",
                    [_line([_word("Page 1 of 1", size=8.0)], y=750)],
                    y=750,
                    height=10,
                ),
            ],
        )
        result = classify_regions([page])
        assert result[0].regions[0].region_role == RegionRole.FOOTER

    def test_middle_region_classified_as_paragraph(self) -> None:
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[
                _region(
                    "r0",
                    [
                        _line([_word("Employee: John Smith")], y=200),
                        _line([_word("Department: Engineering")], y=214),
                        _line([_word("Gross Pay: 5000.00")], y=228),
                    ],
                    y=200,
                    height=42,
                ),
            ],
        )
        result = classify_regions([page])
        assert result[0].regions[0].region_role == RegionRole.PARAGRAPH

    def test_assigns_grouping_and_baseline_keys(self) -> None:
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[
                _region(
                    "r0",
                    [_line([_word("Some body text here.")], y=300)],
                    y=300,
                    height=14,
                ),
            ],
        )
        result = classify_regions([page])
        word = result[0].regions[0].lines[0].words[0]
        assert word.grouping_key is not None
        assert word.baseline_key is not None

    def test_existing_table_role_preserved(self) -> None:
        region = _region("table_0", [_line([_word("Cell A")], y=300)], y=300, height=40)
        region.region_role = RegionRole.TABLE
        region.role_confidence = 0.8
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[region],
        )
        result = classify_regions([page])
        assert result[0].regions[0].region_role == RegionRole.TABLE


class TestBaselineKeyAssignment:
    """Verify baseline_key matches the region role value."""

    def test_header_baseline_key(self) -> None:
        page = PageRecord(
            page_number=1,
            page_type=PageType.TEXT_BASED,
            width_pt=612,
            height_pt=792,
            regions=[
                _region(
                    "r0",
                    [_line([_word("TITLE", size=20.0, font_name="Helvetica-Bold")], y=20)],
                    y=20,
                    height=24,
                ),
            ],
        )
        result = classify_regions([page])
        word = result[0].regions[0].lines[0].words[0]
        assert word.baseline_key == "header"


class TestTableCellSplitting:
    """Verify table cell regions are created when layout hints provide cells."""

    def test_image_page_table_cells_become_regions(self) -> None:
        table_word = _word("CellA", x=20, y=20)
        body_word = _word("Outside", x=300, y=260)

        region = RegionRecord(
            region_id="azure_page_1",
            region_role=RegionRole.UNKNOWN,
            role_confidence=0.0,
            bbox=BoundingBox(x=0, y=0, width=612, height=792),
            lines=[
                LineRecord(words=[table_word], bbox=BoundingBox(x=20, y=20, width=50, height=12)),
                LineRecord(words=[body_word], bbox=BoundingBox(x=300, y=260, width=70, height=12)),
            ],
        )
        page = PageRecord(
            page_number=1,
            page_type=PageType.IMAGE_BASED,
            width_pt=612,
            height_pt=792,
            regions=[region],
        )

        hints = AzureLayoutHints()
        hints.table_cells.append(
            _TableCellHint(
                page_number=1,
                table_index=0,
                row_index=0,
                column_index=0,
                bbox=BoundingBox(x=10, y=10, width=120, height=40),
                content="CellA",
            )
        )

        result = classify_regions([page], hints)
        regions = result[0].regions

        table_regions = [r for r in regions if r.region_role == RegionRole.TABLE]
        assert len(table_regions) == 1
        assert table_regions[0].lines[0].words[0].text == "CellA"
        assert table_regions[0].lines[0].words[0].baseline_key == "table"

        non_table_regions = [r for r in regions if r.region_role != RegionRole.TABLE]
        assert len(non_table_regions) == 1
        assert non_table_regions[0].lines[0].words[0].text == "Outside"
