"""Binary PDF revision chain parsing and grouping."""

import logging
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


def decode_pdf_string(value: bytes) -> str:
    """Decode a PDF string that may be UTF-16 encoded."""
    if value.startswith(b"\xfe\xff"):
        return value[2:].decode("utf-16-be", errors="ignore")
    if value.startswith(b"\xff\xfe"):
        return value[2:].decode("utf-16-le", errors="ignore")
    return value.decode("latin1", errors="ignore")


def parse_pdf_date(date_str: str) -> str:
    """Parse a PDF date string like D:20260308100259+05'30' into readable format."""
    if not date_str:
        return date_str

    cleaned = date_str.strip()
    if cleaned.startswith("D:"):
        cleaned = cleaned[2:]

    cleaned = cleaned.replace("'", "")

    try:
        if len(cleaned) >= 14 and ("+" in cleaned[14:] or "-" in cleaned[14:]):
            base = cleaned[:14]
            tz_part = cleaned[14:]
            sign = 1 if tz_part[0] == "+" else -1
            tz_part = tz_part[1:]
            hours = int(tz_part[:2])
            minutes = int(tz_part[2:4]) if len(tz_part) >= 4 else 0
            tz = timezone(timedelta(hours=sign * hours, minutes=sign * minutes))
            dt = datetime.strptime(base, "%Y%m%d%H%M%S").replace(tzinfo=tz)
        elif len(cleaned) >= 14:
            dt = datetime.strptime(cleaned[:14], "%Y%m%d%H%M%S")
        elif len(cleaned) >= 8:
            dt = datetime.strptime(cleaned[:8], "%Y%m%d")
        else:
            return date_str
        return dt.strftime("%Y-%m-%d %H:%M:%S %Z").strip()
    except (ValueError, IndexError):
        return date_str


def get_pdf_revision_metadata(pdf_path: str) -> tuple[list[dict], dict]:
    """Parse PDF binary data for revision metadata via the startxref/trailer chain.

    Returns (revisions_list, grouped_revisions_dict) where grouped keys are
    (CreationDate, ModDate) tuples.
    """
    with open(pdf_path, "rb") as f:
        data = f.read()

    revisions: list[dict] = []

    startxref_matches = list(re.finditer(rb"startxref\s*(\d+)", data))
    if not startxref_matches:
        return [], {}

    xref_offset = int(startxref_matches[-1].group(1))

    while True:
        trailer_start = data.find(b"trailer", xref_offset)
        if trailer_start == -1:
            break
        trailer_end = data.find(b">>", trailer_start)
        if trailer_end == -1:
            break
        trailer_end += 2
        trailer = data[trailer_start:trailer_end]

        prev_match = re.search(rb"/Prev\s+(\d+)", trailer)
        prev_pointer = int(prev_match.group(1)) if prev_match else None

        info_match = re.search(rb"/Info\s+(\d+)\s+(\d+)\s+R", trailer)
        metadata: dict = {}

        if info_match:
            obj_num = int(info_match.group(1))
            obj_pattern = rb"%d\s+\d+\s+obj(.*?)endobj" % obj_num
            obj_match = re.search(obj_pattern, data, re.S)

            if obj_match:
                info_dict = obj_match.group(1)
                fields = [
                    b"Title", b"Author", b"Subject",
                    b"Creator", b"Producer",
                    b"CreationDate", b"ModDate", b"Keywords",
                ]
                for field_name in fields:
                    match = re.search(
                        rb"/%s\s*\((.*?)\)" % field_name, info_dict, re.S
                    )
                    if match:
                        metadata[field_name.decode()] = decode_pdf_string(match.group(1))

        if "CreationDate" in metadata:
            metadata["CreationDate"] = parse_pdf_date(metadata["CreationDate"])
        if "ModDate" in metadata:
            metadata["ModDate"] = parse_pdf_date(metadata["ModDate"])

        revisions.append({
            "xref_offset": xref_offset,
            "prev_pointer": prev_pointer,
            "metadata": metadata,
        })

        if not prev_pointer:
            break

        xref_offset = prev_pointer

    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for rev in revisions:
        key = (
            rev["metadata"].get("CreationDate", ""),
            rev["metadata"].get("ModDate", ""),
        )
        grouped[key].append(rev)

    return revisions, dict(grouped)
