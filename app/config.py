from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


def _resolve_path(raw_value: str, repo_root: Path) -> Path:
    candidate = Path(raw_value)
    if candidate.is_absolute():
        return candidate
    return (repo_root / candidate).resolve()


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    data_dir: Path
    vector_db_dir: Path
    pdf_dir: Path
    template_dir: Path
    static_dir: Path
    host: str = "127.0.0.1"
    port: int = 8000
    ollama_base_url: str = "http://127.0.0.1:11434"
    chat_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"
    table_name: str = "documents"
    retrieval_k: int = 6
    chunk_size: int = 1200
    chunk_overlap: int = 200
    embedding_batch_size: int = 12

    @classmethod
    def from_env(cls) -> "Settings":
        repo_root = Path(__file__).resolve().parent.parent
        data_dir = _resolve_path(os.getenv("NORMIK_DATA_DIR", "data"), repo_root)
        return cls(
            repo_root=repo_root,
            data_dir=data_dir,
            vector_db_dir=_resolve_path(
                os.getenv("NORMIK_VECTOR_DB_DIR", str(data_dir / "lancedb")),
                repo_root,
            ),
            pdf_dir=_resolve_path(
                os.getenv("NORMIK_PDF_DIR", str(data_dir / "pdfs")),
                repo_root,
            ),
            template_dir=repo_root / "templates",
            static_dir=repo_root / "static",
            host=os.getenv("NORMIK_HOST", "127.0.0.1"),
            port=int(os.getenv("NORMIK_PORT", "8000")),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            chat_model=os.getenv("NORMIK_CHAT_MODEL", "llama3.2:3b"),
            embedding_model=os.getenv("NORMIK_EMBED_MODEL", "nomic-embed-text"),
            table_name=os.getenv("NORMIK_TABLE_NAME", "documents"),
            retrieval_k=int(os.getenv("NORMIK_RETRIEVAL_K", "6")),
            chunk_size=int(os.getenv("NORMIK_CHUNK_SIZE", "1200")),
            chunk_overlap=int(os.getenv("NORMIK_CHUNK_OVERLAP", "200")),
            embedding_batch_size=int(os.getenv("NORMIK_EMBED_BATCH_SIZE", "12")),
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.vector_db_dir.mkdir(parents=True, exist_ok=True)
        self.pdf_dir.mkdir(parents=True, exist_ok=True)
