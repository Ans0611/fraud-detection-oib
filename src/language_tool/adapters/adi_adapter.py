"""Document text extraction adapter — replaces Azure Form Recognizer with pymupdf."""

import io
import logging

import pymupdf

from language_tool.contracts.errors import ErrorDetail, ErrorResponse
from language_tool.contracts.extraction import (
    ExtractionRequest,
    ExtractionResult,
    PageText,
)

logger = logging.getLogger(__name__)


_DOCUMENT_TYPE_KEYWORDS: dict[str, str] = {
    "payslip": "payslip",
    "pay slip": "payslip",
    "salary": "payslip",
    "invoice": "invoice",
    "receipt": "receipt",
    "contract": "contract",
    "agreement": "contract",
    "report": "report",
    "letter": "letter",
    "resume": "resume",
    "certificate": "certificate",
    "statement": "statement",
    "memo": "memo",
    "policy": "policy",
}


def infer_document_type(file_name: str) -> str:
    """Infer document type from the file name using keyword matching."""
    name_lower = file_name.lower()
    for keyword, doc_type in _DOCUMENT_TYPE_KEYWORDS.items():
        if keyword in name_lower:
            return doc_type
    return "unknown"


class AdiAdapterError(Exception):
    """Raised when text extraction fails."""

    def __init__(self, error_response: ErrorResponse) -> None:
        self.error_response = error_response
        super().__init__(error_response.error.message)


class AdiAdapter:
    """Document text extraction adapter using pymupdf (no cloud dependency).

    Accepts the same interface as the former Azure Form Recognizer adapter.
    For PDF files, text is extracted directly with pymupdf.  Image files
    (jpg, png, etc.) require a vision-capable LLM; pass ``api_key`` and
    ``base_url`` to enable that path, otherwise image files return empty text.
    """

    def __init__(
        self,
        endpoint: str = "",
        key: str = "",
        *,
        api_key: str = "",
        base_url: str = "",
        model: str = "gemini-2.5-pro",
    ) -> None:
        # ``endpoint`` and ``key`` are kept for call-site compatibility but unused.
        self._api_key = api_key or key
        self._base_url = base_url or endpoint
        self._model = model

    async def close(self) -> None:
        """No-op — pymupdf holds no persistent connections."""

    async def extract(self, request: ExtractionRequest) -> ExtractionResult:
        """Extract text from a document.

        PDFs are processed locally with pymupdf.  Image files are sent to the
        configured LLM vision endpoint when an API key is available.
        """
        logger.info("Extracting text from file_name=%s", request.file_name)

        content_type = (request.content_type or "").lower()
        is_pdf = "pdf" in content_type or request.file_name.lower().endswith(".pdf")

        try:
            if is_pdf:
                return self._extract_pdf(request)
            return await self._extract_image(request)
        except AdiAdapterError:
            raise
        except Exception as exc:
            logger.error("Text extraction failed for file_name=%s: %s", request.file_name, exc)
            raise AdiAdapterError(
                ErrorResponse(
                    error=ErrorDetail(
                        code="EXTRACTION_FAILED",
                        message=f"Text extraction failed: {exc}",
                        target="adi_adapter",
                    )
                )
            ) from exc

    def _extract_pdf(self, request: ExtractionRequest) -> ExtractionResult:
        doc = pymupdf.open(stream=io.BytesIO(request.file_content), filetype="pdf")
        pages: list[PageText] = []
        for i, page in enumerate(doc):
            text = page.get_text("text") or ""
            pages.append(PageText(page_number=i + 1, text=text))
        doc.close()

        full_text = "\n".join(p.text for p in pages)
        status = "success" if any(p.text.strip() for p in pages) else "partial"
        document_type = infer_document_type(request.file_name)

        logger.info(
            "pymupdf extraction complete for file_name=%s, document_type=%s, pages=%d",
            request.file_name,
            document_type,
            len(pages),
        )

        return ExtractionResult(
            document_type=document_type,
            status=status,
            full_text=full_text,
            pages=pages,
            metadata={
                "content_type": request.content_type,
                "file_name": request.file_name,
                "page_count": str(len(pages)),
            },
        )

    async def _extract_image(self, request: ExtractionRequest) -> ExtractionResult:
        """Extract text from an image file via LLM vision."""
        document_type = infer_document_type(request.file_name)

        if not self._api_key:
            logger.warning(
                "No LLM API key configured; returning empty text for image file_name=%s",
                request.file_name,
            )
            return ExtractionResult(
                document_type=document_type,
                status="partial",
                full_text="",
                pages=[PageText(page_number=1, text="")],
                metadata={"file_name": request.file_name, "content_type": request.content_type},
            )

        import base64
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self._api_key,
            base_url=self._base_url or None,
        )
        b64 = base64.b64encode(request.file_content).decode()
        content_type = request.content_type or "image/png"

        response = await client.chat.completions.create(
            model=self._model,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{content_type};base64,{b64}"},
                    },
                    {
                        "type": "text",
                        "text": "Extract all text from this document image. Return only the plain text, preserving line breaks.",
                    },
                ],
            }],
            temperature=0.0,
            max_tokens=4096,
        )
        await client.close()

        full_text = response.choices[0].message.content or ""
        pages = [PageText(page_number=1, text=full_text)]

        logger.info(
            "LLM vision extraction complete for file_name=%s, document_type=%s",
            request.file_name,
            document_type,
        )

        return ExtractionResult(
            document_type=document_type,
            status="success",
            full_text=full_text,
            pages=pages,
            metadata={"file_name": request.file_name, "content_type": request.content_type},
        )
