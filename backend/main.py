"""FastAPI entry point for kira-rag-server v0.1.

Serves the JSON API and the static frontend (no client installs required).

Run:
    .venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8095
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, rag, routing
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("kira.main")

ALLOWED_SUFFIXES = {".pdf", ".md", ".txt"}

VOICE_STUB_MESSAGE = (
    "Voice pipeline (Whisper STT / Piper TTS) lands in Step 2 — "
    "text chat and RAG are fully functional now."
)

# Shared between uploads and the drop-folder watcher so nothing indexes twice.
_DROP_SEEN: set[str] = set()


async def _drop_folder_watcher() -> None:
    """Watched ingestion folder: any PDF/MD/TXT dropped in gets indexed."""
    while True:
        try:
            for f in sorted(settings.docs_drop_dir.glob("*")):
                if f.suffix.lower() in ALLOWED_SUFFIXES and f.name not in _DROP_SEEN:
                    _DROP_SEEN.add(f.name)
                    try:
                        n = await rag.index_path(f)
                        log.info("drop-folder: indexed %s (%d chunks)", f.name, n)
                    except Exception:
                        log.exception("drop-folder: failed to index %s", f.name)
        except Exception:
            log.exception("drop-folder watcher error")
        await asyncio.sleep(15)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.docs_drop_dir.mkdir(parents=True, exist_ok=True)
    rag.index.load()
    # Only treat drop-folder files as "seen" when the loaded index already
    # covers them — anything else is picked up by the watcher. This makes
    # first-run drops and post-index-loss recovery work as documented.
    indexed_docs = {c.document for c in rag.index.chunks}
    for f in sorted(settings.docs_drop_dir.glob("*")):
        if f.suffix.lower() in ALLOWED_SUFFIXES and f.name in indexed_docs:
            _DROP_SEEN.add(f.name)
    task = asyncio.create_task(_drop_folder_watcher())
    log.info("Public Kira v0.1 ready — privacy mode: %s", settings.privacy_mode)
    yield
    task.cancel()


app = FastAPI(
    title="Public Kira — Intranet RAG Server",
    version=__version__,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Health & config
# ---------------------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "privacy_mode": settings.privacy_mode,
        "models": {
            "llm": settings.llm_model,
            "embeddings": settings.embeddings_model,
            "reranker": settings.reranker_model,
        },
        "indexed_chunks": len(rag.index.chunks),
    }


@app.get("/api/config")
def api_config() -> dict:
    return {
        "privacy_mode": settings.privacy_mode,
        "voice": {"stt": "stub", "tts": "stub", "note": VOICE_STUB_MESSAGE},
    }


# ---------------------------------------------------------------------------
# Chat (hybrid RAG + forms routing injection)
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict:
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    form_matches = routing.router.lookup(message)
    form_context = routing.router.format_for_context(form_matches)

    try:
        contexts = await rag.index.retrieve(message)
    except Exception:
        log.exception("retrieval failed")
        raise HTTPException(status_code=502, detail="retrieval failed — see server log for details")

    try:
        answer = await rag.generate_answer(message, contexts, form_context)
    except Exception:
        log.exception("llm call failed")
        raise HTTPException(status_code=502, detail="LLM endpoint unreachable — see server log for details")

    return {"answer": answer, "citations": contexts, "form_routes": form_matches}


# ---------------------------------------------------------------------------
# Forms routing sidecar
# ---------------------------------------------------------------------------

@app.get("/api/forms")
def forms(q: str = "") -> dict:
    if not q.strip():
        return {"forms": routing.router.forms}
    return {"forms": routing.router.lookup(q)}


# ---------------------------------------------------------------------------
# Documents: upload / list / delete + watched drop folder
# ---------------------------------------------------------------------------

@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=415,
            detail=f"unsupported file type '{suffix}'. Allowed: {', '.join(sorted(ALLOWED_SUFFIXES))}",
        )
    settings.docs_drop_dir.mkdir(parents=True, exist_ok=True)
    dest = settings.docs_drop_dir / filename
    # Stream with a hard cap instead of buffering the whole body in memory.
    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    try:
        with dest.open("wb") as out:
            while True:
                chunk = await file.read(1 << 20)  # 1 MiB at a time
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"file exceeds the {settings.max_upload_mb} MB upload limit (KIRA_MAX_UPLOAD_MB)",
                    )
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    _DROP_SEEN.add(dest.name)
    try:
        n = await rag.index_path(dest)
    except Exception as exc:
        log.exception("indexing failed")
        dest.unlink(missing_ok=True)  # no orphaned, never-retried files
        _DROP_SEEN.discard(dest.name)
        raise HTTPException(status_code=422, detail=f"could not index {dest.name}: {exc}")
    return {"indexed": dest.name, "chunks": n}


@app.get("/api/documents")
def list_documents() -> dict:
    docs: dict[str, int] = {}
    for c in rag.index.chunks:
        docs[c.document] = docs.get(c.document, 0) + 1
    return {"documents": [{"name": k, "chunks": v} for k, v in sorted(docs.items())]}


@app.delete("/api/documents/{name}")
async def delete_document(name: str) -> dict:
    name = Path(name).name  # defense in depth: never accept path separators
    if not await rag.index.remove_document(name):
        raise HTTPException(status_code=404, detail=f"no indexed document named '{name}'")
    _DROP_SEEN.discard(name)
    drop_file = settings.docs_drop_dir / name
    if drop_file.exists():
        drop_file.unlink()
    return {"deleted": name}


# ---------------------------------------------------------------------------
# Voice WebSocket — clean stub hooks for Step 2 (Whisper STT + Piper TTS)
#
# Protocol (JSON messages):
#   client -> {"type": "hello"}
#   server -> {"type": "ready", "stub": true, ...}
#   client -> {"type": "listen_start"} / {"type": "audio_chunk", ...} / {"type": "listen_stop"}
#   server -> {"type": "stt_result", "stub": true, "transcript": null, ...}  (Step 2: real Whisper text)
#   client -> {"type": "speak", "text": "..."}
#   server -> {"type": "tts_begin"} / {"type": "tts_audio", "chunk_b64": ...} / {"type": "tts_done"}
# ---------------------------------------------------------------------------

_LOOPBACK_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


def _origin_allowed(
    origin: str | None,
    host: str | None,
    allowed_origins: tuple[str, ...] = (),
) -> bool:
    """Check the WebSocket Origin header to block cross-site hijacking (CSWSH).

    Browsers always send Origin on a WebSocket handshake; non-browser clients
    usually omit it, so a missing header is allowed. A present Origin must be
    http(s) and either match the Host the page was served from (same-origin
    access on localhost or a LAN address), be a loopback origin, or be listed
    in KIRA_ALLOWED_ORIGINS. Opaque ("null") origins are always rejected.
    """
    if not origin:
        return True  # non-browser clients do not send Origin
    parsed = urlparse(origin.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    normalized = f"{parsed.scheme}://{parsed.netloc}".lower()
    if normalized in allowed_origins:
        return True
    if (parsed.hostname or "").lower() in _LOOPBACK_HOSTNAMES:
        return True
    return bool(host) and parsed.netloc.lower() == host.strip().lower()


@app.websocket("/ws/voice")
async def voice_ws(ws: WebSocket) -> None:
    origin = ws.headers.get("origin")
    host = ws.headers.get("host")
    if not _origin_allowed(origin, host, settings.allowed_origins):
        log.warning("voice websocket rejected: origin=%r host=%r", origin, host)
        await ws.close(code=1008)
        return
    await ws.accept()
    await ws.send_json({"type": "ready", "stub": True, "message": VOICE_STUB_MESSAGE})
    try:
        while True:
            msg = await ws.receive_json()
            mtype = msg.get("type")
            if mtype in ("hello", "listen_start"):
                await ws.send_json({"type": "listening", "stub": True})
            elif mtype in ("audio_chunk", "audio_end"):
                pass  # Step 2: pipe audio to Whisper STT and emit stt_result
            elif mtype == "listen_stop":
                await ws.send_json(
                    {"type": "stt_result", "stub": True, "transcript": None, "message": VOICE_STUB_MESSAGE}
                )
            elif mtype == "speak":
                await ws.send_json({"type": "tts_begin", "stub": True})
                await ws.send_json({"type": "tts_done", "stub": True, "message": VOICE_STUB_MESSAGE})
            else:
                await ws.send_json({"type": "error", "message": f"unknown message type: {mtype}"})
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("voice websocket error")


# Static frontend last so it never shadows the API routes.
app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
