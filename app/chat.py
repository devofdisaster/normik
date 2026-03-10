from __future__ import annotations

from dataclasses import dataclass, field
import json
from threading import Lock
from typing import Iterable
from uuid import uuid4

from app.config import Settings
from app.ollama import OllamaClient
from app.store import SearchResult, VectorStore


@dataclass
class SourceRef:
    source: str
    page: int


@dataclass
class ChatMessage:
    role: str
    content: str
    sources: list[SourceRef] = field(default_factory=list)

    def as_prompt_message(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


class ConversationStore:
    def __init__(self) -> None:
        self._messages: list[ChatMessage] = []
        self._lock = Lock()

    def list_messages(self) -> list[ChatMessage]:
        with self._lock:
            return [
                ChatMessage(
                    role=message.role,
                    content=message.content,
                    sources=list(message.sources),
                )
                for message in self._messages
            ]

    def add_user_message(self, content: str) -> list[dict[str, str]]:
        with self._lock:
            self._messages.append(ChatMessage(role="user", content=content))
            return [message.as_prompt_message() for message in self._messages]

    def add_assistant_message(self, content: str, sources: list[SourceRef]) -> None:
        with self._lock:
            self._messages.append(
                ChatMessage(role="assistant", content=content, sources=list(sources))
            )

    def clear(self) -> None:
        with self._lock:
            self._messages.clear()


class PendingStreamStore:
    def __init__(self) -> None:
        self._pending: dict[str, list[dict[str, str]]] = {}
        self._lock = Lock()

    def create(self, prompt_messages: list[dict[str, str]]) -> str:
        stream_id = uuid4().hex
        with self._lock:
            self._pending[stream_id] = list(prompt_messages)
        return stream_id

    def pop(self, stream_id: str) -> list[dict[str, str]] | None:
        with self._lock:
            return self._pending.pop(stream_id, None)


def sse_event(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class ChatService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.conversation = ConversationStore()
        self.pending_streams = PendingStreamStore()
        self.store = VectorStore(settings)

    def queue_user_message(self, content: str) -> str:
        prompt_messages = self.conversation.add_user_message(content)
        return self.pending_streams.create(prompt_messages)

    def clear_conversation(self) -> None:
        self.conversation.clear()

    def stream_response(self, stream_id: str) -> Iterable[str]:
        prompt_messages = self.pending_streams.pop(stream_id)
        if not prompt_messages:
            yield sse_event("failure", {"message": "Nieznany lub wygasły strumień odpowiedzi."})
            return

        question = prompt_messages[-1]["content"]
        client = OllamaClient(self.settings)
        collected: list[str] = []
        sources: list[SourceRef] = []
        try:
            yield sse_event("status", {"message": "Przeszukiwanie dokumentów"})
            query_embedding = client.embed_texts([question])[0]
            results = self.store.search(query_embedding, limit=self.settings.retrieval_k)

            if results:
                yield sse_event(
                    "status",
                    {"message": f"Znaleziono {len(results)} trafnych fragmentów"},
                )
                sources = _unique_sources(results)
            else:
                yield sse_event(
                    "status",
                    {"message": "Brak trafnych fragmentów, odpowiedź będzie ostrożna"},
                )

            yield sse_event("status", {"message": "Przygotowywanie odpowiedzi"})
            for token in client.stream_chat(
                messages=prompt_messages,
                context_chunks=[_result_to_context(result) for result in results],
            ):
                collected.append(token)
                yield sse_event("token", {"text": token})

            answer = "".join(collected).strip() or "Nie udało się przygotować odpowiedzi."
            sources_suffix = _format_sources_suffix(sources)
            if sources_suffix:
                answer = f"{answer.rstrip()}\n\n{sources_suffix}"
                yield sse_event("token", {"text": f"\n\n{sources_suffix}"})
            self.conversation.add_assistant_message(answer, sources)
            yield sse_event(
                "sources",
                {
                    "items": [
                        {"source": source.source, "page": source.page} for source in sources
                    ]
                },
            )
            yield sse_event("done", {"message": "complete"})
        except Exception as exc:
            yield sse_event("failure", {"message": str(exc)})
        finally:
            client.close()


def _result_to_context(result: SearchResult) -> dict[str, str | int]:
    return {"source": result.source, "page": result.page, "text": result.text}


def _unique_sources(results: list[SearchResult], limit: int = 4) -> list[SourceRef]:
    seen: set[tuple[str, int]] = set()
    items: list[SourceRef] = []
    for result in results:
        key = (result.source, result.page)
        if key in seen:
            continue
        seen.add(key)
        items.append(SourceRef(source=result.source, page=result.page))
        if len(items) >= limit:
            break
    return items


def _format_sources_suffix(sources: list[SourceRef]) -> str:
    if not sources:
        return "Źródła:\n- Brak trafnych fragmentów w bazie dla tego pytania."

    lines = ["Źródła:"]
    for source in sources:
        lines.append(f"- {source.source}, s. {source.page}")
    return "\n".join(lines)
