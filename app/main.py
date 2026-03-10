from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.chat import ChatService
from app.config import Settings
from app.ingest import ingest_pdfs


class ChatRequest(BaseModel):
    message: str


def create_app() -> FastAPI:
    settings = Settings.from_env()
    settings.ensure_directories()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    templates = Jinja2Templates(directory=str(settings.template_dir))
    app.mount("/static", StaticFiles(directory=str(settings.static_dir)), name="static")
    app.state.settings = settings
    app.state.chat_service = ChatService(settings)
    app.state.templates = templates

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        chat_service: ChatService = request.app.state.chat_service
        messages = chat_service.conversation.list_messages()
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "messages": messages,
                "has_messages": bool(messages),
            },
        )

    @app.post("/chat")
    async def create_chat_turn(payload: ChatRequest, request: Request) -> JSONResponse:
        content = payload.message.strip()
        if not content:
            raise HTTPException(status_code=400, detail="Message cannot be empty.")
        chat_service: ChatService = request.app.state.chat_service
        stream_id = chat_service.queue_user_message(content)
        return JSONResponse({"stream_id": stream_id, "message": content})

    @app.get("/streams/{stream_id}")
    async def stream_chat(stream_id: str, request: Request) -> StreamingResponse:
        chat_service: ChatService = request.app.state.chat_service
        headers = {
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
        return StreamingResponse(
            chat_service.stream_response(stream_id),
            media_type="text/event-stream",
            headers=headers,
        )

    @app.post("/reset")
    async def reset_chat(request: Request) -> RedirectResponse:
        chat_service: ChatService = request.app.state.chat_service
        chat_service.clear_conversation()
        return RedirectResponse(url="/", status_code=303)

    @app.get("/health")
    async def health(request: Request) -> JSONResponse:
        settings: Settings = request.app.state.settings
        return JSONResponse({"status": "ok", "data_dir": str(settings.data_dir)})

    return app


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local PDF RAG chat app")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve_parser = subparsers.add_parser("serve", help="Start the local FastAPI app")
    serve_parser.add_argument("--host", default=None)
    serve_parser.add_argument("--port", type=int, default=None)

    ingest_parser = subparsers.add_parser("ingest", help="Populate the vector database from PDFs")
    ingest_parser.add_argument("--pdf-dir", type=Path, default=None)
    ingest_parser.add_argument("--rebuild", action="store_true")

    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    settings = Settings.from_env()
    settings.ensure_directories()

    if args.command == "ingest":
        ingest_pdfs(
            settings=settings,
            pdf_dir=args.pdf_dir,
            rebuild=args.rebuild,
            progress=lambda message: print(message),
        )
        return

    if args.command == "serve":
        uvicorn.run(
            create_app(),
            host=args.host or settings.host,
            port=args.port or settings.port,
        )
        return

    raise RuntimeError(f"Unsupported command: {args.command}")


app = create_app()


if __name__ == "__main__":
    main()
