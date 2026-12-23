from backend.services import pdf_extraction
import pytest


class FakePage:
    def __init__(self, text):
        self._text = text

    def extract_text(self):
        return self._text


class FakePdf:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False


def test_extract_pdf_text_uses_embedded_text_before_docling(monkeypatch, tmp_path):
    pdf_path = tmp_path / "digital-order.pdf"
    pdf_path.write_bytes(b"%PDF-test")
    monkeypatch.setattr(
        pdf_extraction.pdfplumber,
        "open",
        lambda _path: FakePdf([FakePage("Purchase Order HF-TEST-1"), FakePage("Total: PKR 100")]),
    )

    def unexpected_docling(_path):
        raise AssertionError("Docling must not run when embedded text is available.")

    monkeypatch.setattr(pdf_extraction, "_extract_with_docling", unexpected_docling)
    result = pdf_extraction.extract_pdf_text(pdf_path)

    assert "Purchase Order HF-TEST-1" in result
    assert "Total: PKR 100" in result


def test_extract_pdf_text_uses_docling_when_pdf_has_no_embedded_text(monkeypatch, tmp_path):
    pdf_path = tmp_path / "scanned-order.pdf"
    pdf_path.write_bytes(b"%PDF-test")
    monkeypatch.setattr(
        pdf_extraction.pdfplumber,
        "open",
        lambda _path: FakePdf([FakePage(None), FakePage("  ")]),
    )
    monkeypatch.setattr(
        pdf_extraction,
        "_extract_with_docling",
        lambda _path: "Scanned purchase order text",
    )

    assert pdf_extraction.extract_pdf_text(pdf_path) == "Scanned purchase order text"


def test_extract_pdf_text_reports_ocr_failure(monkeypatch, tmp_path):
    pdf_path = tmp_path / "scanned-order.pdf"
    pdf_path.write_bytes(b"%PDF-test")
    monkeypatch.setattr(
        pdf_extraction.pdfplumber,
        "open",
        lambda _path: FakePdf([FakePage(None)]),
    )

    def fail_docling(_path):
        raise RuntimeError("OCR checkpoint could not be loaded")

    monkeypatch.setattr(pdf_extraction, "_extract_with_docling", fail_docling)

    with pytest.raises(RuntimeError, match="OCR checkpoint could not be loaded"):
        pdf_extraction.extract_pdf_text(pdf_path)


def test_extract_pdf_text_rejects_empty_result_from_both_extractors(monkeypatch, tmp_path):
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.write_bytes(b"%PDF-test")
    monkeypatch.setattr(
        pdf_extraction.pdfplumber,
        "open",
        lambda _path: FakePdf([FakePage("")]),
    )
    monkeypatch.setattr(pdf_extraction, "_extract_with_docling", lambda _path: "")

    with pytest.raises(ValueError, match="No readable text"):
        pdf_extraction.extract_pdf_text(pdf_path)
