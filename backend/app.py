"""FastAPI backend for document fraud analysis."""

import json
import tempfile
import uuid
from pathlib import Path

from dotenv import load_dotenv

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import pymupdf  # type: ignore[import-untyped]

load_dotenv()

app = FastAPI(title="Document Fraud Analysis API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_MODULES = {
    "font-analysis",
    "fraud-detection-recon",
    "metadata-analysis",
    "language-tool",
    "spacing-detection",
}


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


def _build_multipart_response(
    json_payload: dict[str, object],
    pdf_bytes: bytes,
    *,
    pdf_filename: str,
) -> Response:
    boundary = f"boundary-{uuid.uuid4().hex}"
    json_part = json.dumps(json_payload, indent=2, sort_keys=True).encode("utf-8")

    parts: list[bytes] = []
    parts.append(
        (
            f"--{boundary}\r\n"
            "Content-Type: application/json\r\n"
            "Content-Disposition: inline; name=\"result\"\r\n\r\n"
        ).encode("utf-8")
        + json_part
        + b"\r\n"
    )
    parts.append(
        (
            f"--{boundary}\r\n"
            "Content-Type: application/pdf\r\n"
            f"Content-Disposition: inline; name=\"debug_pdf\"; filename=\"{pdf_filename}\"\r\n\r\n"
        ).encode("utf-8")
        + pdf_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))

    body = b"".join(parts)
    return Response(content=body, media_type=f"multipart/mixed; boundary={boundary}")


@app.post("/fraud_document_analysis")
async def fraud_document_analysis(
    file: UploadFile = File(...),
    module: str = Form(...),
):
    """Analyze an uploaded document for fraud indicators.

    Args:
        file: PDF file upload.
        module: Which analysis module to run ("font-analysis" or "metadata-analysis").

    Returns:
        JSON result from the selected analysis module.
    """
    normalized_module = module.strip().lower().replace("_", "-")

    if normalized_module not in SUPPORTED_MODULES:
        if module in {"reconciliation", "language"}:
            raise HTTPException(
                status_code=501,
                detail=f"Module '{module}' is not yet implemented.",
            )
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unknown module '{module}'. Supported: {sorted(SUPPORTED_MODULES)}"
            ),
        )

    tmp_path: Path | None = None
    tmp_debug_pdf_path: Path | None = None
    tmp_image_path: Path | None = None
    try:
        contents = await file.read()

        upload_suffix = Path(file.filename or "").suffix or ".pdf"

        # Save uploaded file to a temp directory
        with tempfile.NamedTemporaryFile(
            suffix=upload_suffix, delete=False, dir=tempfile.gettempdir()
        ) as tmp:
            tmp.write(contents)
            tmp_path = Path(tmp.name)

        if normalized_module == "metadata-analysis":
            from metadata_analysis import analyze_pdf_metadata

            result = analyze_pdf_metadata(str(tmp_path))
            return result.model_dump()

        if normalized_module == "font-analysis":
            from font_analysis.config import load_runtime_config
            from font_analysis.debug_pdf import render_debug_pdf
            from font_analysis.models import DocumentRequest, PageModeHint, to_dict
            from font_analysis.pipeline import PipelineFailure, score_document

            config = load_runtime_config()
            request = DocumentRequest(
                pdf_path=tmp_path,
                page_mode_hint=PageModeHint.AUTO,
                document_type=None,
            )
            try:
                response = score_document(request, config)
            except PipelineFailure as exc:
                raise HTTPException(
                    status_code=500,
                    detail={
                        "error_code": exc.payload.error_code,
                        "message": exc.payload.message,
                    },
                )
            result_dict = to_dict(response)
            result_dict.pop("normalized_pages", None)

            tmp_debug_pdf_path = Path(tempfile.gettempdir()) / f"font_analysis_debug_{uuid.uuid4().hex}.pdf"
            render_debug_pdf(response, tmp_path, tmp_debug_pdf_path)
            pdf_bytes = tmp_debug_pdf_path.read_bytes()
            return _build_multipart_response(
                result_dict,
                pdf_bytes,
                pdf_filename=tmp_debug_pdf_path.name,
            )

        if normalized_module == "language-tool":
            from language_tool.api.dependencies import get_config
            from language_tool.contracts.errors import ApiValidationError
            from language_tool.orchestration.api_adapter import ApiOrchestrationAdapter

            adapter = ApiOrchestrationAdapter(get_config())
            file_name = file.filename or "unknown"
            content_type = file.content_type or "application/octet-stream"
            try:
                result = await adapter.process(
                    file_content=contents,
                    file_name=file_name,
                    content_type=content_type,
                )
            except ApiValidationError as exc:
                raise HTTPException(
                    status_code=422, detail=exc.error_response.model_dump()
                )
            finally:
                await adapter.close()
            return result.model_dump()

        if normalized_module == "spacing-detection":
            from spacing_detection.api import ALLOWED_EXTENSIONS, MAX_FILE_SIZE
            from spacing_detection.detector import SpacingFraudDetector

            suffix = Path(file.filename or "").suffix.lower()
            if suffix not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}"
                    ),
                )

            if len(contents) > MAX_FILE_SIZE:
                raise HTTPException(status_code=413, detail="File exceeds 20 MB limit.")

            detector = SpacingFraudDetector()
            target_path = tmp_path
            if suffix == ".pdf":
                tmp_image_path = _render_pdf_first_page(
                    tmp_path,
                    Path(tempfile.gettempdir()) / "spacing_fraud_api",
                )
                target_path = tmp_image_path
            result = detector.analyze(target_path)
            return result.to_report_dict()

        if normalized_module == "fraud-detection-recon":
            from fraud_detection_recon.recon import run

            try:
                result = run(tmp_path)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            return result.model_dump()

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()
        if tmp_debug_pdf_path and tmp_debug_pdf_path.exists():
            tmp_debug_pdf_path.unlink()
        if tmp_image_path and tmp_image_path.exists():
            tmp_image_path.unlink()
