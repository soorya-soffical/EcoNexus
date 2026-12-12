"""Page-by-page PDF text extraction preserving document name and 1-indexed page numbers."""

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass(frozen=True)
class ExtractedPage:
    doc_name: str
    page_number: int
    text: str


def extract_pdf_pages(pdf_path: Path, doc_name: str) -> tuple[int, list[ExtractedPage]]:
    """Extract text from each page of a PDF file.

    Returns (total_page_count, non_empty_pages).
    """
    reader = PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    pages: list[ExtractedPage] = []

    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = " ".join(raw_text.split())
        if cleaned:
            pages.append(
                ExtractedPage(
                    doc_name=doc_name,
                    page_number=idx,
                    text=cleaned,
                )
            )

    return total_pages, pages
