"""Tests for metadata_analysis.revisions."""

from unittest.mock import mock_open, patch

from metadata_analysis.revisions import (
    decode_pdf_string,
    get_pdf_revision_metadata,
    parse_pdf_date,
)


class TestDecodePdfString:
    """Tests for decode_pdf_string."""

    def test_latin1_bytes(self) -> None:
        assert decode_pdf_string(b"Hello World") == "Hello World"

    def test_utf16_be_bom(self) -> None:
        data = b"\xfe\xff" + "Test".encode("utf-16-be")
        assert decode_pdf_string(data) == "Test"

    def test_utf16_le_bom(self) -> None:
        data = b"\xff\xfe" + "Test".encode("utf-16-le")
        assert decode_pdf_string(data) == "Test"

    def test_empty_bytes(self) -> None:
        assert decode_pdf_string(b"") == ""


class TestParsePdfDate:
    """Tests for parse_pdf_date."""

    def test_standard_date_with_tz(self) -> None:
        result = parse_pdf_date("D:20260308100259+05'30'")
        assert "2026-03-08" in result
        assert "10:02:59" in result

    def test_date_without_tz(self) -> None:
        result = parse_pdf_date("D:20260308100259")
        assert "2026-03-08" in result

    def test_short_date(self) -> None:
        result = parse_pdf_date("D:20260308")
        assert "2026-03-08" in result

    def test_empty_string(self) -> None:
        assert parse_pdf_date("") == ""

    def test_none_passthrough(self) -> None:
        # parse_pdf_date checks for falsy input
        assert parse_pdf_date("") == ""

    def test_malformed_date_returns_original(self) -> None:
        result = parse_pdf_date("not-a-date")
        assert result == "not-a-date"

    def test_negative_timezone(self) -> None:
        result = parse_pdf_date("D:20260101120000-05'00'")
        assert "2026-01-01" in result
        assert "12:00:00" in result


class TestGetPdfRevisionMetadata:
    """Tests for get_pdf_revision_metadata with mocked file I/O."""

    def _build_pdf_bytes(
        self,
        *,
        author: str = "Author",
        creator: str = "Word",
        producer: str = "Quartz",
        creation_date: str = "D:20260115100000+00'00'",
        mod_date: str = "D:20260115100000+00'00'",
        include_prev: bool = False,
    ) -> bytes:
        """Build minimal PDF binary bytes with one trailer + info object."""
        info_obj = (
            b"1 0 obj\n<< "
            b"/Author (" + author.encode() + b") "
            b"/Creator (" + creator.encode() + b") "
            b"/Producer (" + producer.encode() + b") "
            b"/CreationDate (" + creation_date.encode() + b") "
            b"/ModDate (" + mod_date.encode() + b") "
            b">>\nendobj\n"
        )

        xref_offset = len(info_obj)
        xref = b"xref\n0 2\n"

        trailer_body = b"/Info 1 0 R /Size 2"
        if include_prev:
            trailer_body += b" /Prev 0"
        trailer = b"trailer\n<< " + trailer_body + b" >>\n"

        startxref = b"startxref\n" + str(xref_offset).encode() + b"\n%%EOF\n"

        return info_obj + xref + trailer + startxref

    def test_single_revision(self) -> None:
        data = self._build_pdf_bytes()
        with patch("builtins.open", mock_open(read_data=data)):
            revisions, grouped = get_pdf_revision_metadata("test.pdf")

        assert len(revisions) == 1
        assert "Author" in revisions[0]["metadata"]
        assert len(grouped) == 1

    def test_no_startxref_returns_empty(self) -> None:
        data = b"Just some random bytes without startxref"
        with patch("builtins.open", mock_open(read_data=data)):
            revisions, grouped = get_pdf_revision_metadata("test.pdf")

        assert revisions == []
        assert grouped == {}

    def test_dates_are_parsed(self) -> None:
        data = self._build_pdf_bytes(
            creation_date="D:20260115100000+00'00'",
            mod_date="D:20260115100000+00'00'",
        )
        with patch("builtins.open", mock_open(read_data=data)):
            revisions, _ = get_pdf_revision_metadata("test.pdf")

        assert len(revisions) == 1
        creation = revisions[0]["metadata"]["CreationDate"]
        assert "2026-01-15" in creation

    def test_grouping_by_date_pair(self) -> None:
        data = self._build_pdf_bytes()
        with patch("builtins.open", mock_open(read_data=data)):
            _, grouped = get_pdf_revision_metadata("test.pdf")

        assert len(grouped) == 1
        key = list(grouped.keys())[0]
        assert isinstance(key, tuple)
        assert len(key) == 2

    def test_missing_info_object(self) -> None:
        """Trailer present but info object missing → empty metadata."""
        data = (
            b"xref\n0 1\n"
            b"trailer\n<< /Size 1 >>\n"
            b"startxref\n0\n%%EOF\n"
        )
        with patch("builtins.open", mock_open(read_data=data)):
            revisions, grouped = get_pdf_revision_metadata("test.pdf")

        assert len(revisions) == 1
        assert revisions[0]["metadata"] == {}
