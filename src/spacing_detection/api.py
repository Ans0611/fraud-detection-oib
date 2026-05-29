"""FastAPI service for spacing-based document fraud detection.

Run:
    uvicorn spacing_detection.api:app --reload

Or:
    python -m spacing_detection.api
"""

import tempfile
import uuid
from enum import Enum
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
import pymupdf  # type: ignore[import-untyped]

from .detector import SpacingFraudDetector
from .models import AnalysisResult
from .utils import save_result_versioned

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

# Known sample images directory
_IMAGES_DIR = Path(__file__).resolve().parents[2] / "Final images" / "Font"

app = FastAPI(
    title="Spacing Fraud Detection API",
    description="Detect document spacing/kerning anomalies that indicate forgery or digital manipulation.",
    version="0.1.0",
)

# Shared detector instance (lazy-init on first request)
_detector: SpacingFraudDetector | None = None


def _get_detector() -> SpacingFraudDetector:
    global _detector
    if _detector is None:
        _detector = SpacingFraudDetector()
    return _detector


def _render_pdf_first_page(pdf_path: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(pdf_path) as doc:
        if doc.page_count == 0:
            raise ValueError("PDF has no pages.")
        page = doc.load_page(0)
        pix = page.get_pixmap(dpi=200)
    out_path = output_dir / f"{pdf_path.stem}_{uuid.uuid4().hex}.png"
    pix.save(out_path)
    return out_path


# ---- Health ---------------------------------------------------------------

@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok"}


# ---- Analysis endpoint ----------------------------------------------------

@app.post(
    "/analyze",
    response_model=AnalysisResult,
    tags=["analysis"],
    summary="Analyze a document image for spacing fraud",
)
async def analyze(file: UploadFile = File(...)):
    """Upload a document image and receive a spacing fraud analysis report."""
    # Validate extension
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    # Read and validate size
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB limit.")

    # Write to a temp file so the detector can read it from disk
    tmp_dir = Path(tempfile.gettempdir()) / "spacing_fraud_api"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    tmp_image_path: Path | None = None
    try:
        tmp_path.write_bytes(contents)
        detector = _get_detector()
        target_path = tmp_path
        if suffix == ".pdf":
            tmp_image_path = _render_pdf_first_page(tmp_path, tmp_dir)
            target_path = tmp_image_path
        result = detector.analyze(target_path)
        saved = save_result_versioned(result)
        result.result_file = str(saved.name)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        tmp_path.unlink(missing_ok=True)
        if tmp_image_path:
            tmp_image_path.unlink(missing_ok=True)


# ---- Report-friendly endpoint ---------------------------------------------

@app.post(
    "/analyze/report",
    tags=["analysis"],
    summary="Analyze and return a human-friendly report",
)
async def analyze_report(file: UploadFile = File(...)):
    """Same as /analyze but returns the flattened report dict."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB limit.")

    tmp_dir = Path(tempfile.gettempdir()) / "spacing_fraud_api"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    tmp_image_path: Path | None = None
    try:
        tmp_path.write_bytes(contents)
        detector = _get_detector()
        target_path = tmp_path
        if suffix == ".pdf":
            tmp_image_path = _render_pdf_first_page(tmp_path, tmp_dir)
            target_path = tmp_image_path
        result = detector.analyze(target_path)
        saved = save_result_versioned(result)
        report = result.to_report_dict()
        report["result_file"] = saved.name
        return JSONResponse(content=report)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        tmp_path.unlink(missing_ok=True)
        if tmp_image_path:
            tmp_image_path.unlink(missing_ok=True)


# ---- Analyze by filename (easy Swagger usage) ----------------------------

def _available_images() -> list[str]:
    """Return image filenames available in the sample images directory."""
    if not _IMAGES_DIR.exists():
        return []
    return sorted(
        p.name for p in _IMAGES_DIR.iterdir()
        if p.suffix.lower() in ALLOWED_EXTENSIONS
    )


@app.get(
    "/images",
    tags=["analysis"],
    summary="List available sample images",
)
async def list_images():
    """Return the list of sample image filenames you can pass to /analyze/by-name."""
    return {"images_dir": str(_IMAGES_DIR), "images": _available_images()}


@app.post(
    "/analyze/by-name",
    tags=["analysis"],
    summary="Analyze a sample image by filename (no upload needed)",
)
async def analyze_by_name(
    filename: str = Query(
        ...,
        description="Image filename from /images list, e.g. Font_misalignment_2.png",
        enum=_available_images(),
    ),
):
    """Pick a sample image by name and get the spacing fraud report. No file upload needed."""
    image_path = _IMAGES_DIR / filename
    if not image_path.exists():
        raise HTTPException(status_code=404, detail=f"Image not found: {filename}")
    if image_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type.")

    tmp_image_path: Path | None = None
    try:
        detector = _get_detector()
        target_path = image_path
        if image_path.suffix.lower() == ".pdf":
            tmp_dir = Path(tempfile.gettempdir()) / "spacing_fraud_api"
            tmp_image_path = _render_pdf_first_page(image_path, tmp_dir)
            target_path = tmp_image_path
        result = detector.analyze(target_path)
        saved = save_result_versioned(result)
        report = result.to_report_dict()
        report["result_file"] = saved.name
        return JSONResponse(content=report)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        if tmp_image_path:
            tmp_image_path.unlink(missing_ok=True)


# ---- Standalone runner ----------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("spacing_detection.api:app", host="0.0.0.0", port=8000, reload=True)
