from __future__ import annotations

from html import escape
from pathlib import Path
import re
from typing import Iterable

from pypdf import PdfReader


WHITESPACE_RE = re.compile(r"\s+")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
ORDERED_LIST_RE = re.compile(r"^\d+\.\s+(.+)$")
UNORDERED_LIST_RE = re.compile(r"^[-*]\s+(.+)$")
STANDALONE_BOLD_RE = re.compile(r"^\*\*(.+?)\*\*$")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")
INLINE_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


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


def render_markdown_html(value: str) -> str:
    lines = value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[str] = []
    paragraph_lines: list[str] = []
    unordered_items: list[str] = []
    ordered_items: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph_lines:
            return
        content = "<br>".join(_render_inline(line) for line in paragraph_lines)
        blocks.append(f"<p>{content}</p>")
        paragraph_lines.clear()

    def flush_unordered_list() -> None:
        if not unordered_items:
            return
        items = "".join(f"<li>{item}</li>" for item in unordered_items)
        blocks.append(f"<ul>{items}</ul>")
        unordered_items.clear()

    def flush_ordered_list() -> None:
        if not ordered_items:
            return
        items = "".join(f"<li>{item}</li>" for item in ordered_items)
        blocks.append(f"<ol>{items}</ol>")
        ordered_items.clear()

    def flush_all() -> None:
        flush_paragraph()
        flush_unordered_list()
        flush_ordered_list()

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            if paragraph_lines:
                flush_paragraph()
            continue

        heading_match = HEADING_RE.match(line)
        if heading_match:
            flush_all()
            level = min(len(heading_match.group(1)) + 2, 6)
            blocks.append(f"<h{level}>{_render_inline(heading_match.group(2))}</h{level}>")
            continue

        standalone_bold_match = STANDALONE_BOLD_RE.match(line)
        if standalone_bold_match:
            flush_all()
            blocks.append(f"<h3>{_render_inline(standalone_bold_match.group(1))}</h3>")
            continue

        unordered_match = UNORDERED_LIST_RE.match(line)
        if unordered_match:
            flush_paragraph()
            flush_ordered_list()
            unordered_items.append(_render_inline(unordered_match.group(1)))
            continue

        ordered_match = ORDERED_LIST_RE.match(line)
        if ordered_match:
            flush_paragraph()
            flush_unordered_list()
            ordered_items.append(_render_inline(ordered_match.group(1)))
            continue

        flush_unordered_list()
        flush_ordered_list()
        paragraph_lines.append(line)

    flush_all()
    return "".join(blocks) if blocks else "<p></p>"


def _render_inline(value: str) -> str:
    escaped = escape(value, quote=False)
    escaped = INLINE_CODE_RE.sub(r"<code>\1</code>", escaped)
    return INLINE_BOLD_RE.sub(r"<strong>\1</strong>", escaped)
