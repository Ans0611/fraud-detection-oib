"""Utility helpers for spacing fraud detection."""

import base64
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def encode_image_to_base64(image_path: str | Path) -> str:
    """Read an image file and return its base64-encoded string."""
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    return base64.b64encode(image_path.read_bytes()).decode("utf-8")


def get_image_media_type(image_path: str | Path) -> str:
    """Return the MIME type string for common image extensions."""
    suffix = Path(image_path).suffix.lower()
    mapping = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    return mapping.get(suffix, "image/png")


def parse_llm_json(raw_text: str) -> dict[str, Any]:
    """Robustly parse JSON from LLM output, stripping markdown fences if present."""
    text = raw_text.strip()
    # Strip ```json ... ``` wrappers
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logging.getLogger(__name__).exception("Failed to parse LLM JSON output")
        raise


def collect_image_paths(folder: str | Path, extensions: tuple = (".png", ".jpg", ".jpeg")) -> list[Path]:
    """Collect all image files from a folder matching the given extensions."""
    folder = Path(folder)
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in extensions)


def save_results_json(
    results: list,
    output_dir: str | Path,
    filename: str = "spacing_analysis_results.json",
) -> Path:
    """Save a list of AnalysisResult objects to a JSON file."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / filename

    report = {
        "analysis_count": len(results),
        "results": [r.to_report_dict() for r in results],
    }
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return out_path


def _next_version(output_dir: Path, prefix: str) -> int:
    """Scan existing files and return the next version number."""
    pattern = re.compile(rf"^{re.escape(prefix)}_v(\d+)\.json$")
    max_ver = 0
    if output_dir.exists():
        for p in output_dir.iterdir():
            m = pattern.match(p.name)
            if m:
                max_ver = max(max_ver, int(m.group(1)))
    return max_ver + 1


_RESULTS_DIR = Path(__file__).parent / "results"


def save_result_versioned(
    result,
    output_dir: str | Path | None = None,
    prefix: str = "spacing_analysis",
) -> Path:
    """Save a single AnalysisResult with auto-incrementing version.

    File naming: ``<prefix>_v<N>.json`` where N auto-increments.
    """
    output_dir = Path(output_dir) if output_dir else _RESULTS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    version = _next_version(output_dir, prefix)
    filename = f"{prefix}_v{version}.json"
    out_path = output_dir / filename

    report_dict = result.to_report_dict()
    report = {
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image": report_dict["image"],
        "fraud_score": report_dict["fraud_score"],
        "summary": report_dict["summary"],
        "signals": report_dict["signals"],
    }
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return out_path
