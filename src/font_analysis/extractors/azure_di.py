"""LLM vision-based extraction for image-based and raster pages.

Replaces Azure Document Intelligence with an OpenAI-compatible LLM vision
endpoint (e.g. Gemini 2.5 Pro via its OpenAI-compatible API, or GPT-4.1).
Class and function names are preserved for interface compatibility.
"""

from __future__ import annotations

import base64
import io
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI

from font_analysis.config import GENERIC_CSS_FAMILIES, LLMVisionConfig
from font_analysis.models import (
    BoundingBox,
    ErrorPayload,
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

_EXTRACTION_PROMPT = """\
Analyze this document page image for font consistency analysis.
Extract every visible text word with its approximate bounding box and font properties.

Return ONLY a valid JSON object — no markdown, no explanation:
{
  "page_width_pt": <estimated page width in points; use 595 for A4 portrait>,
  "page_height_pt": <estimated page height in points; use 842 for A4 portrait>,
  "words": [
    {
      "text": "<word>",
      "x_frac": <left edge as 0.0-1.0 fraction of page width>,
      "y_frac": <top edge as 0.0-1.0 fraction of page height>,
      "w_frac": <word width as fraction of page width>,
      "h_frac": <word height as fraction of page height>,
      "font_name": "<font family name or null>",
      "is_bold": <true | false | null>,
      "is_italic": <true | false | null>
    }
  ]
}
"""


@dataclass(frozen=True)
class _TableCellHint:
    """Minimal table-cell geometry hint used by the layout classifier."""

    page_number: int
    table_index: int
    row_index: int
    column_index: int
    bbox: "BoundingBox | None"
    content: str = ""


def _normalize_font_family(
    font_name: str,
    aliases: "dict[str, str] | None",
) -> str:
    """Normalize a font family name using an alias map.

    Handles CSS font stacks (comma-separated), generic CSS family keywords,
    and case-insensitive lookups.
    """
    if not aliases:
        return font_name

    if "," in font_name:
        candidates = [f.strip().strip("'\"") for f in font_name.split(",")]
        real = [c for c in candidates if c.lower() not in GENERIC_CSS_FAMILIES]
        if not real:
            return font_name
        return _lookup_alias(real[0], aliases)

    return _lookup_alias(font_name, aliases)


def _lookup_alias(name: str, aliases: "dict[str, str]") -> str:
    if name in aliases:
        return aliases[name]
    lower = name.lower()
    for key, value in aliases.items():
        if key.lower() == lower:
            return value
    return name


class AzureExtractionError(Exception):
    """Raised when LLM vision extraction fails (name kept for interface compatibility)."""

    def __init__(self, payload: ErrorPayload) -> None:
        self.payload = payload
        super().__init__(payload.message)


class AzureLayoutHints:
    """Structured layout evidence (name kept for interface compatibility).

    LLM vision does not return table/KV-pair structure, so all collections
    are empty. The pipeline degrades gracefully when hints are absent.
    """

    def __init__(self) -> None:
        self.table_regions: list = []
        self.table_cells: list = []
        self.paragraph_roles: dict = {}
        self.kv_pairs: list = []
        self.logo_regions: dict = {}


def extract_azure_di_pages(
    pdf_path: Path,
    config: LLMVisionConfig,
    *,
    page_numbers: list[int] | None = None,
) -> tuple[list[PageRecord], AzureLayoutHints]:
    """Extract pages using LLM vision (replaces Azure Document Intelligence).

    Sends each rasterized page image to an OpenAI-compatible vision endpoint
    and parses the structured JSON response into ``PageRecord`` objects.

    Raises ``AzureExtractionError`` on configuration or extraction failure.
    """
    if not config.is_configured():
        raise AzureExtractionError(
            ErrorPayload(
                error_code="llm_vision_not_configured",
                message="LLM_API_KEY is required for image-based page extraction.",
                exit_code=2,
                source_file=str(pdf_path),
                fail_closed=True,
            )
        )

    try:
        import pymupdf
        from font_analysis.vision import rasterize_page
    except ImportError as exc:
        raise AzureExtractionError(
            ErrorPayload(
                error_code="dependency_missing",
                message=f"Required dependency missing: {exc}",
                exit_code=1,
                source_file=str(pdf_path),
                fail_closed=True,
            )
        ) from exc

    with pymupdf.open(pdf_path) as doc:
        total_pages = doc.page_count
        page_size_map: dict[int, tuple[float, float]] = {}
        for i, page in enumerate(doc):
            rect = page.rect
            page_size_map[i + 1] = (float(rect.width), float(rect.height))

    pages_to_process = page_numbers or list(range(1, total_pages + 1))

    client = OpenAI(
        api_key=config.api_key,
        base_url=config.base_url or None,
    )

    pages: list[PageRecord] = []
    for page_num in pages_to_process:
        width_pt, height_pt = page_size_map.get(page_num, (595.0, 842.0))
        try:
            rendered = rasterize_page(pdf_path, page_number=page_num, dpi=144)
            buf = io.BytesIO()
            rendered.image.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode()

            response = client.chat.completions.create(
                model=config.model,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"},
                        },
                        {"type": "text", "text": _EXTRACTION_PROMPT},
                    ],
                }],
                temperature=0.0,
                max_tokens=4096,
                response_format={"type": "json_object"},
            )

            raw = response.choices[0].message.content or "{}"
            data = json.loads(raw)
            pages.append(_parse_llm_page(data, page_num, width_pt, height_pt))

        except AzureExtractionError:
            raise
        except Exception as exc:
            logger.warning("LLM vision extraction failed for page %d: %s", page_num, exc)
            pages.append(_empty_page(page_num, width_pt, height_pt))

    return pages, AzureLayoutHints()


def _parse_llm_page(
    data: dict,
    page_number: int,
    width_pt: float,
    height_pt: float,
) -> PageRecord:
    words: list[WordToken] = []
    for w in data.get("words", []):
        text = str(w.get("text", "")).strip()
        if not text:
            continue
        x = float(w.get("x_frac", 0.0)) * width_pt
        y = float(w.get("y_frac", 0.0)) * height_pt
        ww = max(1.0, float(w.get("w_frac", 0.05)) * width_pt)
        wh = max(1.0, float(w.get("h_frac", 0.02)) * height_pt)
        words.append(WordToken(
            text=text,
            bbox=BoundingBox(x=x, y=y, width=ww, height=wh),
            confidence=0.9,
            font=FontMetadata(
                name=w.get("font_name") or None,
                is_bold=w.get("is_bold"),
                is_italic=w.get("is_italic"),
            ),
            extraction_source=ExtractionSource.AZURE_DI,
        ))

    region = RegionRecord(
        region_id=f"llm_page_{page_number}",
        region_role=RegionRole.UNKNOWN,
        role_confidence=0.0,
        lines=_cluster_words_by_y(words, height_pt),
    )
    return PageRecord(
        page_number=page_number,
        page_type=PageType.IMAGE_BASED,
        width_pt=width_pt,
        height_pt=height_pt,
        supports_character_metadata=False,
        supports_kerning_analysis=False,
        regions=[region],
    )


def _empty_page(page_number: int, width_pt: float, height_pt: float) -> PageRecord:
    return PageRecord(
        page_number=page_number,
        page_type=PageType.IMAGE_BASED,
        width_pt=width_pt,
        height_pt=height_pt,
        supports_character_metadata=False,
        supports_kerning_analysis=False,
        regions=[],
    )


def _cluster_words_by_y(words: list[WordToken], height_pt: float) -> list[LineRecord]:
    if not words:
        return []
    sorted_words = sorted(
        words,
        key=lambda w: (w.bbox.y if w.bbox else 0.0, w.bbox.x if w.bbox else 0.0),
    )
    lines: list[LineRecord] = []
    current: list[WordToken] = [sorted_words[0]]
    current_y = sorted_words[0].bbox.y if sorted_words[0].bbox else 0.0
    current_h = sorted_words[0].bbox.height if sorted_words[0].bbox else height_pt * 0.02

    for word in sorted_words[1:]:
        wy = word.bbox.y if word.bbox else 0.0
        wh = word.bbox.height if word.bbox else current_h
        if abs(wy - current_y) < max(current_h, wh) * 0.5:
            current.append(word)
        else:
            lines.append(LineRecord(words=current, bbox=_words_bbox(current)))
            current = [word]
            current_y = wy
            current_h = wh

    lines.append(LineRecord(words=current, bbox=_words_bbox(current)))
    return lines


def _words_bbox(words: list[WordToken]) -> BoundingBox | None:
    boxes = [w.bbox for w in words if w.bbox]
    if not boxes:
        return None
    x0 = min(b.x for b in boxes)
    y0 = min(b.y for b in boxes)
    x1 = max(b.x + b.width for b in boxes)
    y1 = max(b.y + b.height for b in boxes)
    return BoundingBox(x=x0, y=y0, width=x1 - x0, height=y1 - y0)
