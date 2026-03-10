from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import lancedb

from app.config import Settings


@dataclass
class SearchResult:
    id: str
    source: str
    source_path: str
    page: int
    chunk_index: int
    text: str
    score: float


class VectorStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = lancedb.connect(str(settings.vector_db_dir))

    def reset(self) -> None:
        if self.settings.table_name in self.db.table_names():
            self.db.drop_table(self.settings.table_name)

    def add_documents(self, records: list[dict[str, Any]]) -> None:
        if not records:
            return
        if self.settings.table_name in self.db.table_names():
            table = self.db.open_table(self.settings.table_name)
            table.add(records)
            return
        self.db.create_table(self.settings.table_name, data=records)

    def search(self, query_vector: list[float], limit: int) -> list[SearchResult]:
        if self.settings.table_name not in self.db.table_names():
            return []
        table = self.db.open_table(self.settings.table_name)
        rows = table.search(query_vector).limit(limit).to_list()
        return [
            SearchResult(
                id=row["id"],
                source=row["source"],
                source_path=row["source_path"],
                page=int(row["page"]),
                chunk_index=int(row["chunk_index"]),
                text=row["text"],
                score=float(row.get("_distance", 0.0)),
            )
            for row in rows
        ]
