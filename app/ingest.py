from __future__ import annotations

from hashlib import sha1
from pathlib import Path
from typing import Callable

from app.config import Settings
from app.ollama import OllamaClient
from app.store import VectorStore
from app.text import extract_pdf_chunks, iter_pdf_files


ProgressCallback = Callable[[str], None]


def _batched(items: list[dict], batch_size: int) -> list[list[dict]]:
    return [items[index : index + batch_size] for index in range(0, len(items), batch_size)]


def _chunk_id(source_path: str, page: int, chunk_index: int, text: str) -> str:
    digest = sha1(f"{source_path}:{page}:{chunk_index}:{text}".encode("utf-8")).hexdigest()
    return digest


def ingest_pdfs(
    *,
    settings: Settings,
    pdf_dir: Path | None = None,
    rebuild: bool = False,
    progress: ProgressCallback | None = None,
) -> int:
    log = progress or (lambda message: None)
    target_dir = pdf_dir or settings.pdf_dir
    pdf_files = list(iter_pdf_files(target_dir))
    if not pdf_files:
        raise RuntimeError(f"No PDF files found in {target_dir}.")

    settings.ensure_directories()
    store = VectorStore(settings)
    if rebuild:
        log(f"Resetting vector table '{settings.table_name}'.")
        store.reset()

    client = OllamaClient(settings)
    inserted = 0
    try:
        for pdf_path in pdf_files:
            log(f"Reading {pdf_path.name}...")
            chunks = extract_pdf_chunks(
                pdf_path,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
            if not chunks:
                log(f"Skipping {pdf_path.name}: no extractable text.")
                continue

            for batch in _batched(chunks, settings.embedding_batch_size):
                embeddings = client.embed_texts([item["text"] for item in batch])
                records = []
                for chunk, embedding in zip(batch, embeddings):
                    records.append(
                        {
                            "id": _chunk_id(
                                chunk["source_path"],
                                chunk["page"],
                                chunk["chunk_index"],
                                chunk["text"],
                            ),
                            "source": chunk["source"],
                            "source_path": chunk["source_path"],
                            "page": chunk["page"],
                            "chunk_index": chunk["chunk_index"],
                            "text": chunk["text"],
                            "vector": embedding,
                        }
                    )
                store.add_documents(records)
                inserted += len(records)
            log(f"Indexed {len(chunks)} chunks from {pdf_path.name}.")
    finally:
        client.close()

    log(f"Completed ingestion. Inserted {inserted} chunks.")
    return inserted
