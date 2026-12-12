"""Text chunking with overlap while preserving document name and page number metadata."""

from dataclasses import dataclass

from app.rag.pdf_extractor import ExtractedPage


@dataclass(frozen=True)
class TextChunk:
    chunk_id: str
    doc_id: str
    doc_name: str
    page_number: int
    chunk_index: int
    char_start: int
    char_end: int
    text: str


def chunk_pages(
    doc_id: str,
    pages: list[ExtractedPage],
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[TextChunk]:
    """Split extracted pages into overlapping chunks without crossing page boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    chunks: list[TextChunk] = []

    for page in pages:
        text = page.text
        length = len(text)
        start = 0
        chunk_idx = 0

        while start < length:
            end = min(start + chunk_size, length)

            # Prefer breaking on a sentence or whitespace boundary when not at EOF
            if end < length:
                boundary = text.rfind(". ", start + chunk_size // 2, end)
                if boundary != -1:
                    end = boundary + 1
                else:
                    ws = text.rfind(" ", start + chunk_size // 2, end)
                    if ws != -1:
                        end = ws

            slice_text = text[start:end].strip()
            if slice_text:
                chunks.append(
                    TextChunk(
                        chunk_id=f"{doc_id}_p{page.page_number}_c{chunk_idx}",
                        doc_id=doc_id,
                        doc_name=page.doc_name,
                        page_number=page.page_number,
                        chunk_index=chunk_idx,
                        char_start=start,
                        char_end=end,
                        text=slice_text,
                    )
                )
                chunk_idx += 1

            if end >= length:
                break
            start = max(end - chunk_overlap, start + 1)

    return chunks
