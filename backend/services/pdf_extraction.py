from pathlib import Path

from langchain_docling import DoclingLoader
from langchain_docling.loader import ExportType


def extract_pdf_text(file_path: Path) -> str:
    loader = DoclingLoader(
        file_path=str(file_path),
        export_type=ExportType.MARKDOWN,
    )

    documents = loader.load()

    return "\n\n".join(
        document.page_content
        for document in documents
    ).strip()