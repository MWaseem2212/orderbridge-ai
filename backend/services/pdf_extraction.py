from pathlib import Path

import pdfplumber
from backend.core.observability import observe_ai_operation


def _extract_embedded_text(file_path: Path) -> str:
    """Extract selectable text without invoking OCR or model checkpoints."""
    pages_text: list[str] = []

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text and page_text.strip():
                pages_text.append(page_text.strip())

    return "\n\n".join(pages_text).strip()


def _extract_with_docling(file_path: Path) -> str:
    """Use Docling as a fallback for scanned or layout-heavy PDFs."""
    from langchain_docling import DoclingLoader
    from langchain_docling.loader import ExportType
    loader = DoclingLoader(
        file_path=str(file_path),
        export_type=ExportType.MARKDOWN,
    )
    documents = loader.load()

    return "\n\n".join(
        document.page_content
        for document in documents
        if document.page_content and document.page_content.strip()
    ).strip()


@observe_ai_operation(name="orderbridge-pdf-text-extraction", component="pdf_extraction")
def extract_pdf_text(file_path: Path) -> str:
    """
    Prefer embedded PDF text; invoke OCR/layout processing only when needed.

    This avoids sending ordinary digital PDFs through OCR, which also avoids
    the current RapidOCR/PyTorch checkpoint compatibility failure for those PDFs.
    """
    file_path = Path(file_path)

    try:
        embedded_text = _extract_embedded_text(file_path)
    except Exception as exc:
        embedded_text = ""
        embedded_text_error = exc
    else:
        embedded_text_error = None

    if embedded_text:
        return embedded_text

    try:
        docling_text = _extract_with_docling(file_path)
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}"
        if embedded_text_error is not None:
            raise RuntimeError(
                "PDF text extraction and OCR fallback both failed. "
                f"Embedded-text error: {type(embedded_text_error).__name__}: "
                f"{embedded_text_error}. OCR error: {detail}"
            ) from exc
        raise RuntimeError(
            "No selectable text was found in the PDF and OCR fallback failed. "
            f"OCR error: {detail}"
        ) from exc

    if not docling_text:
        raise ValueError(
            "No readable text was found in this PDF. "
            "It may be scanned, blank, or image-only."
        )

    return docling_text
