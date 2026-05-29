"""PDF metadata extraction using pymupdf and pypdf."""

import logging

import pymupdf
from pypdf import PdfReader

logger = logging.getLogger(__name__)


def extract_metadata(pdf_path: str) -> dict:
    """Extract comprehensive metadata from a PDF file.

    Returns a dict with keys: document_metadata, structure_metadata,
    xmp_metadata, page_metadata, font_metadata, image_metadata,
    annotation_metadata.
    """
    metadata: dict = {
        "document_metadata": {},
        "structure_metadata": {},
        "xmp_metadata": {},
        "page_metadata": [],
        "font_metadata": [],
        "image_metadata": [],
        "annotation_metadata": [],
    }

    # --- pypdf: document-level metadata ---
    try:
        reader = PdfReader(pdf_path)
        info = reader.metadata

        metadata["document_metadata"] = {
            "title": info.title if info else None,
            "author": info.author if info else None,
            "subject": info.subject if info else None,
            "creator": info.creator if info else None,
            "producer": info.producer if info else None,
            "creation_date": str(info.creation_date) if info and info.creation_date else None,
            "modification_date": str(info.modification_date) if info and info.modification_date else None,
            "keywords": info.keywords if info else None,
        }

        metadata["structure_metadata"] = {
            "page_count": len(reader.pages),
            "is_encrypted": reader.is_encrypted,
            "pdf_version": reader.pdf_header,
        }
    except Exception:
        logger.warning("pypdf failed to read '%s'; document/structure metadata unavailable", pdf_path)

    # --- pymupdf: XMP, page, font, image, annotation metadata ---
    try:
        doc = pymupdf.open(pdf_path)
    except Exception:
        logger.warning("pymupdf failed to open '%s'; XMP/page metadata unavailable", pdf_path)
        return metadata

    try:
        metadata["xmp_metadata"] = doc.metadata

        for page_index in range(len(doc)):
            page = doc[page_index]

            metadata["page_metadata"].append({
                "page_number": page_index + 1,
                "rotation": page.rotation,
                "width": page.rect.width,
                "height": page.rect.height,
                "mediabox": list(page.mediabox),
                "cropbox": list(page.cropbox),
            })

            for font in page.get_fonts(full=True):
                metadata["font_metadata"].append({
                    "page": page_index + 1,
                    "xref": font[0],
                    "name": font[3],
                    "type": font[4],
                    "encoding": font[5],
                    "embedded": font[6],
                })

            for img in page.get_images(full=True):
                metadata["image_metadata"].append({
                    "page": page_index + 1,
                    "xref": img[0],
                    "width": img[2],
                    "height": img[3],
                    "bpc": img[4],
                    "colorspace": img[5],
                    "image_name": img[7],
                })

            annot = page.first_annot
            while annot:
                metadata["annotation_metadata"].append({
                    "page": page_index + 1,
                    "type": annot.type[1],
                    "content": annot.info.get("content"),
                    "title": annot.info.get("title"),
                    "creation_date": annot.info.get("creationDate"),
                    "modification_date": annot.info.get("modDate"),
                })
                annot = annot.next
    finally:
        doc.close()

    return metadata
