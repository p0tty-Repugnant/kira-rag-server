# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **WebSocket Origin check**: `/ws/voice` now validates the `Origin` header
  before accepting the handshake (CSWSH hardening). Same-host and loopback
  origins are allowed, other origins are rejected with HTTP 403 / close code
  `1008`, and extra origins can be allowed with `KIRA_ALLOWED_ORIGINS`.
  Requests without an `Origin` header (non-browser clients) are still allowed.

## [0.1.1] - 2026-12-30

Post-release audit fixes (first tag after the v0.1.0 public launch).

### Fixed

- **Drop-folder first run**: files present in `docs/drop/` at startup are now
  indexed when the loaded index doesn't already cover them. Previously they
  were silently marked "seen" and never indexed — breaking both the
  drop-then-start flow for new users and the documented post-index-loss
  recovery in DEPLOYMENT.md.
- **Privacy badge accuracy**: RFC1918 detection now parses IPs properly
  (`ipaddress`): only `172.16–31.*` counts as private (was: any `172.*`),
  and DNS hostnames are never treated as local — the badge errs toward
  `CLOUD API — EXCERPTS SENT`.
- **Concurrent-indexing race**: `HybridIndex` mutations are serialized with an
  `asyncio.Lock`; overlapping uploads could previously leave embeddings rows
  misaligned with chunks (silent wrong-document dense results).
- **Upload handling**: request bodies stream in 1 MiB chunks with a
  `KIRA_MAX_UPLOAD_MB` cap (default 100 MB, `413` on overflow) instead of
  buffering whole files in memory; a failed index no longer leaves an
  orphaned, never-retried file behind in `docs/drop/`.

### Changed

- `DELETE /api/documents/{name}` sanitizes the name (`Path.name`) as defense
  in depth and is now async; `502` error details are generic (internals go to
  the server log only).
- Version is single-sourced from `backend/__init__.py::__version__` (was
  duplicated in three places).
- Licensing wording corrected to MIT-only (README/CONTRIBUTING said "open-core
  MIT/Apache 2.0" while shipping an MIT LICENSE).
- Added `requirements.lock.txt` (verified dependency snapshot) for
  reproducible installs; `requirements.txt` remains the loose declaration.
- Docs: CONFIGURATION.md privacy-mode section and forms-sidecar reload note
  corrected; API.md documents `413` and the generic `502` shape; ROADMAP
  Step 2 gains the `/ws/voice` Origin-check (CSWSH) task.
- Added an SVG favicon (silences the `/favicon.ico` 404 noise in browser
  consoles).

## [0.1.0] - 2026-12-29

Initial public scaffold — a minimal, working intranet RAG server.

### Added

- **Backend (FastAPI, Python 3.11+)**
  - `backend/config.py` — `.env`-driven settings; defaults point at a
    llama-swap instance (`qwen4-35b-a3b` / `embed-bge-m3` / `rerank-bge-m3`
    at `http://127.0.0.1:11434/v1`); automatic LOCAL/CLOUD privacy detection.
  - `backend/rag.py` — structure-aware parsing (PDF pages / MD headings /
    TXT), 1,200-char chunks with 200-char overlap, hybrid retrieval
    (BM25 + dense embeddings + Reciprocal Rank Fusion + cross-encoder
    rerank), strict citation & refusal contract (temperature clamped
    0.0–0.2), graceful degradation to BM25-only when model endpoints are
    down, numpy index snapshot in `data/index/`.
  - `backend/routing.py` — `data/forms_routing.json` sidecar with normalized
    exact lookup and verbatim context injection.
  - `backend/main.py` — `/health`, `/api/docs`, `/api/chat`, `/api/config`,
    `/api/forms`, `/api/documents` (POST/GET/DELETE), `/ws/voice` stub,
    watched `docs/drop/` ingestion folder, static frontend mount.
- **Frontend (vanilla HTML/JS/CSS, no build step)**
  - Two-pane UI: chat + static portrait with audio-reactive speaking ring;
    Citations & Form Routing drawer; Indexed Documents panel.
  - Clickable inline `[n]` citations expanding verbatim source text.
  - LOCAL ONLY / CLOUD API privacy badge.
  - Hold-Spacebar / mic push-to-talk wired to the `/ws/voice` stub protocol.
  - Silent-by-default (text first; voice is opt-in).
- **Data**
  - `data/forms_routing.json` with a clearly labeled public-sample STD 215
    template entry.
- **Eval**
  - `eval/golden_set.json` (3 placeholder entries) and `eval/run_eval.py`
    scoring retrieval precision + citation accuracy.
- **Docs**
  - `README.md`, plus `docs/`: ARCHITECTURE, API, CONFIGURATION, DEPLOYMENT,
    EVALUATION, ROADMAP, and dead-simple user guides for field clients and
    the kiosk admin (main client).
- **Project**
  - MIT `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`,
    `CODE_OF_CONDUCT.md`, issue/PR templates, `.env.example`,
    `requirements.txt`, `.gitignore`.

### Known limitations (v0.1)

- In-process numpy vector store (no ChromaDB/Qdrant yet).
- No authentication — LAN-only deployment assumed.
- Whisper STT / Piper TTS are stubbed behind a final WebSocket protocol.
- Drop-folder ingestion polls every 15 s (no filesystem events yet).
