import io
from pypdf import PdfReader

from app.models import ChunkRecord


def parse_pdf_to_chunks(
    pdf_bytes: bytes,
    doc_name: str,
    chunk_size: int = 1200,
    overlap: int = 150,
) -> list[ChunkRecord]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    out: list[ChunkRecord] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or '').strip()
        if not text:
            continue

        i = 0
        while i < len(text):
            j = min(len(text), i + chunk_size)
            out.append(
                ChunkRecord(
                    chunk_id=f'{doc_name}::p{page_idx}::{i}-{j}',
                    text=text[i:j],
                    doc_name=doc_name,
                    page_num=page_idx,
                    start_char=i,
                    end_char=j,
                )
            )
            if j == len(text):
                break
            i = max(0, j - overlap)

    return out
