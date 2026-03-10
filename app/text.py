from __future__ import annotations

from pathlib import Path
import re
from typing import Iterable

from pypdf import PdfReader


WHITESPACE_RE = re.compile(r"\s+")


def clean_text(value: str) -> str:
    normalized = value.replace("\x00", " ").strip()
    return WHITESPACE_RE.sub(" ", normalized)


def chunk_text(text: str, *, chunk_size: int, chunk_overlap: int) -> list[str]:
    paragraphs = [clean_text(part) for part in re.split(r"\n\s*\n", text) if clean_text(part)]
    if not paragraphs:
        return []

    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        candidate = f"{buffer}\n\n{paragraph}".strip() if buffer else paragraph
        if len(candidate) <= chunk_size:
            buffer = candidate
            continue

        if buffer:
            chunks.append(buffer)
        if len(paragraph) <= chunk_size:
            buffer = paragraph
            continue

        start = 0
        while start < len(paragraph):
            end = start + chunk_size
            chunks.append(paragraph[start:end])
            if end >= len(paragraph):
                break
            start = max(end - chunk_overlap, start + 1)
        buffer = ""

    if buffer:
        chunks.append(buffer)
    return chunks


def extract_pdf_chunks(
    pdf_path: Path,
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> list[dict]:
    reader = PdfReader(str(pdf_path))
    results: list[dict] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").replace("\x00", " ").strip()
        if not text:
            continue
        for chunk_index, chunk in enumerate(
            chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        ):
            results.append(
                {
                    "source": pdf_path.name,
                    "source_path": str(pdf_path),
                    "page": page_number,
                    "chunk_index": chunk_index,
                    "text": chunk,
                }
            )
    return results


def iter_pdf_files(pdf_dir: Path) -> Iterable[Path]:
    return sorted(path for path in pdf_dir.rglob("*.pdf") if path.is_file())
