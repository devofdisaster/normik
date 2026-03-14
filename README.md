# Normik

Local PDF chat application built around:

- FastAPI for the web server
- a server-rendered HTML UI with vanilla JavaScript and SSE streaming
- LanceDB as the embedded vector database
- Ollama for local embeddings and chat generation

The app is designed for a single local user. There is no authentication and it should be bound to `127.0.0.1`.

## Requirements

- Python 3.9+
- Ollama running locally
- Two local Ollama models pulled in advance:
  - chat model: `qwen2.5:7b` by default
  - embedding model: `nomic-embed-text` by default

Pull the default models once:

```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

Install the Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Ingest PDFs

Put PDFs into `data/pdfs/`, or point the command at another directory.

```bash
python3 -m app.main ingest --rebuild
```

Optional custom source directory:

```bash
python3 -m app.main ingest --pdf-dir /path/to/pdfs --rebuild
```

The vector database is stored in `data/lancedb/`.

## Run the app

```bash
python3 -m app.main serve
```

Or use the helper scripts from the repository root:

```bash
./start.sh
```

```bat
start.bat
```

Open `http://127.0.0.1:8000`.

## Portability

To move the app to another machine and keep it offline:

1. Copy the repository.
2. Copy `data/lancedb/`.
3. Ensure the target machine has Python, the installed dependencies, Ollama, and the same local models.
4. Run `python3 -m app.main serve`.

If you want to re-index on the target machine too, also copy `data/pdfs/`.

## Configuration

Environment variables:

- `NORMIK_HOST`
- `NORMIK_PORT`
- `NORMIK_DATA_DIR`
- `NORMIK_VECTOR_DB_DIR`
- `NORMIK_PDF_DIR`
- `NORMIK_CHAT_MODEL`
- `NORMIK_EMBED_MODEL`
- `NORMIK_TABLE_NAME`
- `NORMIK_RETRIEVAL_K`
- `OLLAMA_BASE_URL`

The default configuration assumes a local Ollama instance at `http://127.0.0.1:11434`.
By default, chat generation uses `qwen2.5:7b` and embeddings use `nomic-embed-text`.
