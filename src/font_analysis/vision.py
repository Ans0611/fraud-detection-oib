"""Low-DPI image helpers for optional LLM visual alignment checks."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Sequence
from dataclasses import dataclass
import io
from pathlib import Path

from PIL import Image, ImageDraw
import pypdfium2 as pdfium

from font_analysis.models import BoundingBox, WordToken

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
PIXEL_ALIGNMENT_MARGIN_PT = 4.0
PIXEL_ALIGNMENT_DARKNESS_THRESHOLD = 220
PIXEL_ALIGNMENT_MIN_GUIDE_SAMPLES = 2
PIXEL_ALIGNMENT_TOLERANCE_RATIO = 0.12
COMPACT_BLOB_TOP_RATIO = 0.28
COMPACT_BLOB_MIN_COMPONENT_PIXELS = 20
COMPACT_BLOB_MIN_COMPONENT_WIDTH_PX = 4
COMPACT_BLOB_MIN_COMPONENT_HEIGHT_PX = 8
COMPACT_BLOB_MIN_FILL_RATIO = 0.08
COMPACT_BLOB_MAX_COMPONENT_WIDTH_RATIO = 0.28
COMPACT_BLOB_MAX_COMPONENT_HEIGHT_RATIO = 0.55
COMPACT_BLOB_MIN_COMPONENTS = 4
ASCENDER_CHARACTERS = set("bdfhklt")
DESCENDER_CHARACTERS = set("gjpqy")
XHEIGHT_CHARACTERS = set("aceimnorsuvwxz")
GUIDE_COLORS = {
    "ascender_top": (214, 40, 40),
    "xheight_top": (32, 120, 219),
    "xheight_bottom": (46, 160, 67),
    "descender_bottom": (203, 126, 31),
}


@dataclass(slots=True)
class RasterizedRegion:
    """In-memory rasterized region prepared for LLM image input."""

    image_bytes: bytes
    mime_type: str
    width_px: int
    height_px: int
    page_number: int
    dpi: int
    crop_bbox_pt: BoundingBox | None = None


@dataclass(slots=True)
class RenderedPage:
    """Rendered page image and metadata used for pixel-level detectors."""

    image: Image.Image
    page_number: int
    dpi: int
    scale: float
    page_size_pt: tuple[float, float] | None = None


@dataclass(slots=True)
class PixelAlignmentResult:
    """Fitted pixel guides and line-level deviation summary."""

    guide_lines_px: dict[str, float]
    guide_sample_counts: dict[str, int]
    tolerance_px: float
    median_character_height_px: float
    max_deviation_px: float
    deviating_characters: list[dict[str, object]]
    crop_bbox_pt: BoundingBox
    annotated_image: Image.Image


@dataclass(slots=True)
class RasterComponent:
    """Connected dark-pixel component detected in a raster text region."""

    left_px: int
    top_px: int
    right_px: int
    bottom_px: int
    ink_pixels: int
    fill_ratio: float

    @property
    def width_px(self) -> int:
        return self.right_px - self.left_px + 1

    @property
    def height_px(self) -> int:
        return self.bottom_px - self.top_px + 1

    @property
    def center_y_px(self) -> float:
        return (self.top_px + self.bottom_px) / 2.0


@dataclass(slots=True)
class CompactTextBlobAlignmentResult:
    """Guide-fit summary for a compact raster text blob."""

    blob_bbox_px: tuple[int, int, int, int]
    blob_bbox_pt: BoundingBox
    guide_lines_px: dict[str, float]
    guide_sample_counts: dict[str, int]
    tolerance_px: float
    median_component_height_px: float
    max_deviation_px: float
    deviating_components: list[dict[str, object]]
    component_count: int
    annotated_image: Image.Image


def rasterize_page(source_file: Path, *, page_number: int = 1, dpi: int) -> RenderedPage:
    """Rasterize a full page for downstream pixel-based analysis."""

    image, crop_bbox = _render_region(source_file, page_number=page_number, bbox_pt=None, dpi=dpi)
    scale = _scale_for_source(source_file, dpi=dpi)
    page_size_pt = None
    if crop_bbox is None:
        page_size_pt = (image.width / scale, image.height / scale)
    return RenderedPage(
        image=image.convert("RGB"),
        page_number=page_number,
        dpi=dpi,
        scale=scale,
        page_size_pt=page_size_pt,
    )


def detect_line_pixel_alignment(
    rendered_page: RenderedPage,
    *,
    line_words: Sequence[WordToken],
    margin_pt: float = PIXEL_ALIGNMENT_MARGIN_PT,
    darkness_threshold: int = PIXEL_ALIGNMENT_DARKNESS_THRESHOLD,
    min_guide_samples: int = PIXEL_ALIGNMENT_MIN_GUIDE_SAMPLES,
    tolerance_ratio: float = PIXEL_ALIGNMENT_TOLERANCE_RATIO,
) -> PixelAlignmentResult | None:
    """Fit four typography guide lines from dark pixels inside character boxes.

    The returned annotated image contains four horizontal guides:
    1. Ascender top for letters like d and b
    2. X-height top for letters like c and a
    3. X-height bottom for letters like c and a
    4. Descender bottom for letters like y and g
    """

    line_bbox = _merge_word_bboxes(line_words)
    if line_bbox is None:
        return None

    alpha_characters = [
        character
        for word in line_words
        for character in word.characters
        if character.bbox is not None and character.character.isalpha()
    ]
    if len(alpha_characters) < 3:
        return None

    crop_bbox_pt = _expand_bbox(line_bbox, margin_pt=margin_pt, page_size_pt=rendered_page.page_size_pt)
    crop_box_px = _bbox_to_pixel_box(crop_bbox_pt, scale=rendered_page.scale, image_size=rendered_page.image.size)
    grayscale_crop = rendered_page.image.crop(crop_box_px).convert("L")
    annotated_image = grayscale_crop.convert("RGB")
    guide_samples: dict[str, list[float]] = defaultdict(list)
    sample_records: list[dict[str, object]] = []
    character_heights: list[float] = []

    for character in alpha_characters:
        pixel_box = _relative_pixel_box(character.bbox, crop_box_px, scale=rendered_page.scale, image_size=grayscale_crop.size)
        if pixel_box is None:
            continue
        ink_bounds = _find_ink_bounds(grayscale_crop, pixel_box, darkness_threshold=darkness_threshold)
        if ink_bounds is None:
            continue
        top_px, bottom_px = ink_bounds
        character_heights.append(bottom_px - top_px)
        sample_records.extend(_character_sample_records(character.character, pixel_box, top_px, bottom_px, guide_samples))

    if len(guide_samples["xheight_top"]) < min_guide_samples or len(guide_samples["xheight_bottom"]) < min_guide_samples:
        return None
    if not character_heights:
        return None

    median_character_height_px = sorted(character_heights)[len(character_heights) // 2]
    guide_lines_px = _fit_guide_lines(guide_samples, median_character_height_px)
    tolerance_px = max(1.0, median_character_height_px * tolerance_ratio)
    deviating_characters: list[dict[str, object]] = []
    max_deviation_px = 0.0

    for record in sample_records:
        guide_name = str(record["guide"])
        if len(guide_samples[guide_name]) < min_guide_samples:
            continue
        deviation = abs(float(record["position_px"]) - guide_lines_px[guide_name])
        max_deviation_px = max(max_deviation_px, deviation)
        if deviation <= tolerance_px:
            continue
        pixel_box = record["bbox_px"]
        deviating_characters.append(
            {
                "character": record["character"],
                "guide": guide_name,
                "deviation_px": round(deviation, 3),
                "bbox_px": {
                    "left": pixel_box[0],
                    "top": pixel_box[1],
                    "right": pixel_box[2],
                    "bottom": pixel_box[3],
                },
            }
        )

    _draw_guide_overlay(annotated_image, guide_lines_px)
    return PixelAlignmentResult(
        guide_lines_px={name: round(value, 3) for name, value in guide_lines_px.items()},
        guide_sample_counts={name: len(values) for name, values in guide_samples.items()},
        tolerance_px=round(tolerance_px, 3),
        median_character_height_px=round(median_character_height_px, 3),
        max_deviation_px=round(max_deviation_px, 3),
        deviating_characters=deviating_characters,
        crop_bbox_pt=crop_bbox_pt,
        annotated_image=annotated_image,
    )


def detect_compact_text_blob_alignment(
    rendered_page: RenderedPage,
    *,
    top_ratio: float = COMPACT_BLOB_TOP_RATIO,
    darkness_threshold: int = PIXEL_ALIGNMENT_DARKNESS_THRESHOLD,
    tolerance_ratio: float = PIXEL_ALIGNMENT_TOLERANCE_RATIO,
) -> list[CompactTextBlobAlignmentResult]:
    """Detect misaligned compact text blobs from raster pixels only.

    This path is intended for image-based headers where OCR or character boxes are
    unavailable. It groups connected dark components into compact text blobs and
    fits the same four guide lines used by the character-aware detector.
    """

    header_bottom_px = max(1, int(round(rendered_page.image.height * top_ratio)))
    header_crop = rendered_page.image.crop((0, 0, rendered_page.image.width, header_bottom_px)).convert("L")
    components = _find_dark_components(header_crop, darkness_threshold=darkness_threshold)
    if not components:
        return []

    results: list[CompactTextBlobAlignmentResult] = []
    for line_components in _group_components_into_lines(components):
        for blob_components in _group_line_into_blobs(line_components):
            result = _fit_compact_blob_alignment(
                header_crop,
                blob_components,
                scale=rendered_page.scale,
                tolerance_ratio=tolerance_ratio,
            )
            if result is not None:
                results.append(result)
    return sorted(results, key=lambda result: result.max_deviation_px, reverse=True)


def rasterize_region_as_jpeg(
    source_file: Path,
    *,
    page_number: int = 1,
    bbox_pt: BoundingBox | None = None,
    dpi: int,
    jpeg_quality: int,
    max_image_side_px: int,
) -> RasterizedRegion:
    """Rasterize a PDF page or image file into a compact JPEG byte payload."""

    image, crop_bbox = _render_region(source_file, page_number=page_number, bbox_pt=bbox_pt, dpi=dpi)
    image = _downscale_image(image, max_image_side_px=max_image_side_px)

    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=jpeg_quality, optimize=True)
    return RasterizedRegion(
        image_bytes=buffer.getvalue(),
        mime_type="image/jpeg",
        width_px=image.width,
        height_px=image.height,
        page_number=page_number,
        dpi=dpi,
        crop_bbox_pt=crop_bbox,
    )


def _render_region(source_file: Path, *, page_number: int, bbox_pt: BoundingBox | None, dpi: int) -> tuple[Image.Image, BoundingBox | None]:
    suffix = source_file.suffix.lower()
    if suffix == ".pdf":
        document = pdfium.PdfDocument(str(source_file))
        page = document[page_number - 1]
        scale = dpi / 72.0
        image = page.render(scale=scale).to_pil()
        if bbox_pt is None:
            return image, None
        crop_box = _bbox_to_pixel_box(bbox_pt, scale=scale, image_size=image.size)
        return image.crop(crop_box), bbox_pt

    if suffix in IMAGE_SUFFIXES:
        image = Image.open(source_file)
        return image, None

    raise ValueError(f"Unsupported rasterization source: {source_file}")


def _find_dark_components(image: Image.Image, *, darkness_threshold: int) -> list[RasterComponent]:
    width, height = image.size
    pixels = image.load()
    visited = bytearray(width * height)
    max_component_width = max(1, int(width * COMPACT_BLOB_MAX_COMPONENT_WIDTH_RATIO))
    max_component_height = max(1, int(height * COMPACT_BLOB_MAX_COMPONENT_HEIGHT_RATIO))
    components: list[RasterComponent] = []

    for y in range(height):
        row_offset = y * width
        for x in range(width):
            index = row_offset + x
            if visited[index] or pixels[x, y] >= darkness_threshold:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            visited[index] = 1
            min_x = max_x = x
            min_y = max_y = y
            ink_pixels = 0

            while queue:
                current_x, current_y = queue.popleft()
                ink_pixels += 1
                min_x = min(min_x, current_x)
                max_x = max(max_x, current_x)
                min_y = min(min_y, current_y)
                max_y = max(max_y, current_y)

                for next_x, next_y in (
                    (current_x + 1, current_y),
                    (current_x - 1, current_y),
                    (current_x, current_y + 1),
                    (current_x, current_y - 1),
                ):
                    if next_x < 0 or next_y < 0 or next_x >= width or next_y >= height:
                        continue
                    next_index = (next_y * width) + next_x
                    if visited[next_index] or pixels[next_x, next_y] >= darkness_threshold:
                        continue
                    visited[next_index] = 1
                    queue.append((next_x, next_y))

            component_width = max_x - min_x + 1
            component_height = max_y - min_y + 1
            if ink_pixels < COMPACT_BLOB_MIN_COMPONENT_PIXELS:
                continue
            if component_width < COMPACT_BLOB_MIN_COMPONENT_WIDTH_PX or component_height < COMPACT_BLOB_MIN_COMPONENT_HEIGHT_PX:
                continue
            if component_width > max_component_width or component_height > max_component_height:
                continue

            fill_ratio = ink_pixels / float(component_width * component_height)
            if fill_ratio < COMPACT_BLOB_MIN_FILL_RATIO:
                continue

            components.append(
                RasterComponent(
                    left_px=min_x,
                    top_px=min_y,
                    right_px=max_x,
                    bottom_px=max_y,
                    ink_pixels=ink_pixels,
                    fill_ratio=fill_ratio,
                )
            )

    return components


def _group_components_into_lines(components: Sequence[RasterComponent]) -> list[list[RasterComponent]]:
    sorted_components = sorted(components, key=lambda component: (component.top_px, component.left_px))
    lines: list[list[RasterComponent]] = []
    for component in sorted_components:
        assigned = False
        for line_components in lines:
            heights = [item.height_px for item in line_components]
            median_height = _median([float(height) for height in heights])
            line_center_y = _median([item.center_y_px for item in line_components])
            if abs(component.center_y_px - line_center_y) <= max(6.0, median_height * 0.9):
                line_components.append(component)
                assigned = True
                break
        if not assigned:
            lines.append([component])
    return lines


def _group_line_into_blobs(line_components: Sequence[RasterComponent]) -> list[list[RasterComponent]]:
    sorted_components = sorted(line_components, key=lambda component: component.left_px)
    if not sorted_components:
        return []

    median_height = _median([float(component.height_px) for component in sorted_components])
    gap_threshold = max(8.0, median_height * 2.4)
    blobs: list[list[RasterComponent]] = []
    current_blob: list[RasterComponent] = [sorted_components[0]]

    for component in sorted_components[1:]:
        previous = current_blob[-1]
        gap = component.left_px - previous.right_px
        if gap <= gap_threshold:
            current_blob.append(component)
            continue
        blobs.append(current_blob)
        current_blob = [component]

    if current_blob:
        blobs.append(current_blob)

    filtered_blobs: list[list[RasterComponent]] = []
    for blob_components in blobs:
        blob_bbox = _merge_component_bboxes(blob_components)
        if blob_bbox is None:
            continue
        blob_width = blob_bbox[2] - blob_bbox[0] + 1
        if len(blob_components) < COMPACT_BLOB_MIN_COMPONENTS:
            continue
        if blob_width < median_height * 2.5:
            continue
        filtered_blobs.append(blob_components)
    return filtered_blobs


def _fit_compact_blob_alignment(
    header_crop: Image.Image,
    blob_components: Sequence[RasterComponent],
    *,
    scale: float,
    tolerance_ratio: float,
) -> CompactTextBlobAlignmentResult | None:
    blob_bbox_px = _merge_component_bboxes(blob_components)
    if blob_bbox_px is None:
        return None

    heights = [float(component.height_px) for component in blob_components]
    if len(heights) < COMPACT_BLOB_MIN_COMPONENTS:
        return None
    median_height = _median(heights)
    core_components = [
        component for component in blob_components if (median_height * 0.7) <= component.height_px <= (median_height * 1.15)
    ]
    if len(core_components) < 2:
        core_components = list(blob_components)

    xheight_top = _median([float(component.top_px) for component in core_components])
    xheight_bottom = _median([float(component.bottom_px) for component in core_components])
    ascender_candidates = [
        float(component.top_px)
        for component in blob_components
        if component.top_px < xheight_top - max(1.0, median_height * 0.08)
    ]
    descender_candidates = [
        float(component.bottom_px)
        for component in blob_components
        if component.bottom_px > xheight_bottom + max(1.0, median_height * 0.08)
    ]
    ascender_top = _median(ascender_candidates) if len(ascender_candidates) >= 2 else xheight_top - (median_height * 0.18)
    descender_bottom = (
        _median(descender_candidates) if len(descender_candidates) >= 2 else xheight_bottom + (median_height * 0.18)
    )

    guide_lines_px = {
        "ascender_top": ascender_top,
        "xheight_top": xheight_top,
        "xheight_bottom": xheight_bottom,
        "descender_bottom": descender_bottom,
    }
    tolerance_px = max(1.5, median_height * tolerance_ratio)
    deviating_components: list[dict[str, object]] = []
    max_deviation_px = 0.0

    for component in blob_components:
        expected_top = ascender_top if component.top_px < xheight_top - max(1.0, median_height * 0.08) else xheight_top
        expected_bottom = (
            descender_bottom
            if component.bottom_px > xheight_bottom + max(1.0, median_height * 0.08)
            else xheight_bottom
        )
        deviation = max(abs(component.top_px - expected_top), abs(component.bottom_px - expected_bottom))
        max_deviation_px = max(max_deviation_px, deviation)
        if deviation <= tolerance_px:
            continue
        deviating_components.append(
            {
                "deviation_px": round(deviation, 3),
                "bbox_px": {
                    "left": component.left_px,
                    "top": component.top_px,
                    "right": component.right_px,
                    "bottom": component.bottom_px,
                },
                "fill_ratio": round(component.fill_ratio, 3),
            }
        )

    blob_crop = header_crop.crop(blob_bbox_px).convert("RGB")
    _draw_guide_overlay(
        blob_crop,
        {
            guide_name: guide_value - blob_bbox_px[1]
            for guide_name, guide_value in guide_lines_px.items()
        },
    )
    draw = ImageDraw.Draw(blob_crop)
    draw.rectangle([(0, 0), (blob_crop.width - 1, blob_crop.height - 1)], outline=(255, 140, 0), width=1)

    return CompactTextBlobAlignmentResult(
        blob_bbox_px=blob_bbox_px,
        blob_bbox_pt=BoundingBox(
            x=blob_bbox_px[0] / scale,
            y=blob_bbox_px[1] / scale,
            width=(blob_bbox_px[2] - blob_bbox_px[0]) / scale,
            height=(blob_bbox_px[3] - blob_bbox_px[1]) / scale,
        ),
        guide_lines_px={name: round(value, 3) for name, value in guide_lines_px.items()},
        guide_sample_counts={
            "ascender_top": len(ascender_candidates),
            "xheight_top": len(core_components),
            "xheight_bottom": len(core_components),
            "descender_bottom": len(descender_candidates),
        },
        tolerance_px=round(tolerance_px, 3),
        median_component_height_px=round(median_height, 3),
        max_deviation_px=round(max_deviation_px, 3),
        deviating_components=deviating_components,
        component_count=len(blob_components),
        annotated_image=blob_crop,
    )


def _scale_for_source(source_file: Path, *, dpi: int) -> float:
    if source_file.suffix.lower() == ".pdf":
        return dpi / 72.0
    return 1.0


def _bbox_to_pixel_box(bbox: BoundingBox, *, scale: float, image_size: tuple[int, int]) -> tuple[int, int, int, int]:
    left = int(max(0, bbox.x * scale))
    top = int(max(0, bbox.y * scale))
    right = int(min(image_size[0], (bbox.x + bbox.width) * scale))
    bottom = int(min(image_size[1], (bbox.y + bbox.height) * scale))
    if right <= left:
        right = min(image_size[0], left + 1)
    if bottom <= top:
        bottom = min(image_size[1], top + 1)
    return (left, top, right, bottom)


def _merge_word_bboxes(line_words: Sequence[WordToken]) -> BoundingBox | None:
    boxes = [word.bbox for word in line_words if word.bbox is not None]
    if not boxes:
        return None
    min_x = min(box.x for box in boxes)
    min_y = min(box.y for box in boxes)
    max_x = max(box.x + box.width for box in boxes)
    max_y = max(box.y + box.height for box in boxes)
    return BoundingBox(x=min_x, y=min_y, width=max_x - min_x, height=max_y - min_y)


def _merge_component_bboxes(components: Sequence[RasterComponent]) -> tuple[int, int, int, int] | None:
    if not components:
        return None
    left = min(component.left_px for component in components)
    top = min(component.top_px for component in components)
    right = max(component.right_px for component in components)
    bottom = max(component.bottom_px for component in components)
    return (left, top, right + 1, bottom + 1)


def _expand_bbox(bbox: BoundingBox, *, margin_pt: float, page_size_pt: tuple[float, float] | None) -> BoundingBox:
    min_x = bbox.x - margin_pt
    min_y = bbox.y - margin_pt
    max_x = bbox.x + bbox.width + margin_pt
    max_y = bbox.y + bbox.height + margin_pt
    if page_size_pt is not None:
        page_width_pt, page_height_pt = page_size_pt
        min_x = max(0.0, min_x)
        min_y = max(0.0, min_y)
        max_x = min(page_width_pt, max_x)
        max_y = min(page_height_pt, max_y)
    return BoundingBox(x=min_x, y=min_y, width=max_x - min_x, height=max_y - min_y)


def _relative_pixel_box(
    bbox: BoundingBox | None,
    crop_box_px: tuple[int, int, int, int],
    *,
    scale: float,
    image_size: tuple[int, int],
) -> tuple[int, int, int, int] | None:
    if bbox is None:
        return None
    absolute_box = _bbox_to_pixel_box(bbox, scale=scale, image_size=(crop_box_px[2], crop_box_px[3]))
    left = max(0, absolute_box[0] - crop_box_px[0])
    top = max(0, absolute_box[1] - crop_box_px[1])
    right = min(image_size[0], absolute_box[2] - crop_box_px[0])
    bottom = min(image_size[1], absolute_box[3] - crop_box_px[1])
    if right <= left or bottom <= top:
        return None
    return (left, top, right, bottom)


def _find_ink_bounds(image: Image.Image, pixel_box: tuple[int, int, int, int], *, darkness_threshold: int) -> tuple[int, int] | None:
    box_image = image.crop(pixel_box)
    width, height = box_image.size
    top_px: int | None = None
    bottom_px: int | None = None
    for y in range(height):
        row_has_ink = False
        for x in range(width):
            if box_image.getpixel((x, y)) <= darkness_threshold:
                row_has_ink = True
                break
        if row_has_ink and top_px is None:
            top_px = pixel_box[1] + y
        if row_has_ink:
            bottom_px = pixel_box[1] + y
    if top_px is None or bottom_px is None:
        return None
    return (top_px, bottom_px)


def _character_sample_records(
    character: str,
    pixel_box: tuple[int, int, int, int],
    top_px: int,
    bottom_px: int,
    guide_samples: dict[str, list[float]],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    lower = character.lower()
    if _is_ascender_character(character):
        guide_samples["ascender_top"].append(float(top_px))
        records.append({"character": character, "guide": "ascender_top", "position_px": float(top_px), "bbox_px": pixel_box})
    if lower in XHEIGHT_CHARACTERS:
        guide_samples["xheight_top"].append(float(top_px))
        guide_samples["xheight_bottom"].append(float(bottom_px))
        records.append({"character": character, "guide": "xheight_top", "position_px": float(top_px), "bbox_px": pixel_box})
        records.append({"character": character, "guide": "xheight_bottom", "position_px": float(bottom_px), "bbox_px": pixel_box})
    if lower in DESCENDER_CHARACTERS:
        guide_samples["descender_bottom"].append(float(bottom_px))
        records.append({"character": character, "guide": "descender_bottom", "position_px": float(bottom_px), "bbox_px": pixel_box})
    return records


def _fit_guide_lines(guide_samples: dict[str, list[float]], median_character_height_px: float) -> dict[str, float]:
    ascender_top = _median(guide_samples["ascender_top"]) if guide_samples["ascender_top"] else _median(guide_samples["xheight_top"]) - (median_character_height_px * 0.18)
    xheight_top = _median(guide_samples["xheight_top"]) if guide_samples["xheight_top"] else ascender_top + (median_character_height_px * 0.18)
    xheight_bottom = _median(guide_samples["xheight_bottom"]) if guide_samples["xheight_bottom"] else ascender_top + (median_character_height_px * 0.78)
    descender_bottom = _median(guide_samples["descender_bottom"]) if guide_samples["descender_bottom"] else xheight_bottom + (median_character_height_px * 0.18)
    return {
        "ascender_top": ascender_top,
        "xheight_top": xheight_top,
        "xheight_bottom": xheight_bottom,
        "descender_bottom": descender_bottom,
    }


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return float(ordered[middle])
    return float((ordered[middle - 1] + ordered[middle]) / 2.0)


def _is_ascender_character(character: str) -> bool:
    return character.isalpha() and (character.isupper() or character.lower() in ASCENDER_CHARACTERS)


def _draw_guide_overlay(image: Image.Image, guide_lines_px: dict[str, float]) -> None:
    draw = ImageDraw.Draw(image)
    width = image.width - 1
    for guide_name, position in guide_lines_px.items():
        draw.line([(0, position), (width, position)], fill=GUIDE_COLORS[guide_name], width=1)


def _downscale_image(image: Image.Image, *, max_image_side_px: int) -> Image.Image:
    largest_side = max(image.size)
    if largest_side <= max_image_side_px:
        return image
    scale = max_image_side_px / float(largest_side)
    new_size = (
        max(1, int(round(image.width * scale))),
        max(1, int(round(image.height * scale))),
    )
    return image.resize(new_size, Image.Resampling.LANCZOS)