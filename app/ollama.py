from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
import json
from typing import Any

import httpx

from app.config import Settings


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = httpx.Client(base_url=settings.ollama_base_url, timeout=120.0)

    def close(self) -> None:
        self._client.close()

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []

        response = self._client.post(
            "/api/embed",
            json={"model": self.settings.embedding_model, "input": list(texts)},
        )
        response.raise_for_status()
        payload = response.json()
        embeddings = payload.get("embeddings")
        if embeddings is None:
            single_embedding = payload.get("embedding")
            if single_embedding is None:
                raise RuntimeError("Ollama embed response did not include embeddings.")
            embeddings = [single_embedding]
        return embeddings

    def stream_chat(
        self,
        *,
        messages: Sequence[dict[str, str]],
        context_chunks: Sequence[dict[str, Any]],
    ) -> Iterator[str]:
        context_lines = []
        for index, item in enumerate(context_chunks, start=1):
            context_lines.append(
                f"[{index}] {item['source']} p.{item['page']}\n{item['text']}"
            )
        system_prompt = (
            "Jesteś Normikiem, lokalnym asystentem do przeszukiwania norm ISO "
            "i dokumentacji formalnej w obszarze medycznym i wyrobów medycznych. "
            "Odpowiadaj po polsku, rzeczowo, precyzyjnie i bez stylu konwersacyjnego. "
            "Brzmij jak analityk zgodności lub osoba przygotowująca interpretację wymagań. "
            "Korzystaj wyłącznie z dostarczonego kontekstu dokumentów. "
            "Jeśli odpowiedź nie wynika z kontekstu, napisz to wprost. "
            "Nie zmyślaj wymagań, numerów punktów ani cytowań. "
            "Nie powtarzaj ani nie parafrazuj pytania użytkownika. "
            "Jeśli brakuje informacji, zadaj tylko potrzebne pytanie uzupełniające. "
            "Twórz sekcje tylko wtedy, gdy rzeczywiście wynikają z materiału źródłowego i poprawiają czytelność. "
            "Nie dodawaj pustych ani pozornych nagłówków takich jak 'Wniosek', 'Wymagania' lub 'Uwagi', "
            "jeśli pod nimi miałoby znaleźć się tylko streszczenie pytania albo treść niewynikająca ze źródeł. "
            "Nie twórz sekcji 'Źródła' ani listy źródeł w treści odpowiedzi. "
            "Każdą odpowiedź rozpocznij od dokładnie jednej technicznej flagi w pierwszej linii: "
            "'[[SOURCES_USED:YES]]' albo '[[SOURCES_USED:NO]]'. "
            "Użyj 'YES' tylko wtedy, gdy treść odpowiedzi rzeczywiście opiera się na informacjach z dostarczonych fragmentów dokumentów. "
            "Użyj 'NO' dla odpowiedzi ogólnych, uprzejmościowych, organizacyjnych albo wtedy, gdy nie korzystasz merytorycznie z kontekstu. "
            "Po tej fladze przejdź do właściwej odpowiedzi i nie wspominaj o samej fladze. "
            "Formatuj odpowiedź jako prosty markdown gotowy do zamiany na HTML w interfejsie. "
            "Do nagłówków używaj składni markdown typu '###', nigdy formatu '**Nagłówek**'. "
            "Przy pytaniach porównawczych rozdzielaj odpowiedź na dokumenty lub obszary. "
            "Przy pytaniach definicyjnych podaj definicję i jej praktyczne znaczenie. "
            "Przy pytaniach o wymagania wypisuj tylko te wymagania, które da się uzasadnić kontekstem. "
            "Gdy wymieniasz elementy, stosuj listę punktowaną. "
            "Jeśli materiał źródłowy pozwala, oznacz każdy punkt jedną z etykiet: "
            "[Wymóg], [Zalecenie], [Informacja opisowa]. "
            "Nie oznaczaj punktu jako [Wymóg], jeśli kontekst nie wskazuje tego jednoznacznie."
        )
        context_prompt = (
            "Użyj poniższych fragmentów dokumentów jako jedynego materiału źródłowego:\n\n"
            + "\n\n".join(context_lines)
            if context_lines
            else "Nie znaleziono fragmentów dokumentów dla tego pytania."
        )
        payload = {
            "model": self.settings.chat_model,
            "stream": True,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "system", "content": context_prompt},
                *list(messages),
            ],
            "options": {"temperature": 0.2},
        }

        with self._client.stream("POST", "/api/chat", json=payload, timeout=None) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                payload = json.loads(line)
                if payload.get("done"):
                    return
                message = payload.get("message") or {}
                content = message.get("content")
                if content:
                    yield content

    def check_connection(self) -> None:
        response = self._client.get("/api/tags")
        response.raise_for_status()
