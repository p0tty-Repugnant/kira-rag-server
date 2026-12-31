# Public Kira — kira-rag-server

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Status v0.1](https://img.shields.io/badge/status-v0.1%20early--access-orange)
![LOCAL ONLY](https://img.shields.io/badge/privacy-local--only%20by%20default-green)

A standalone, MIT-licensed, **server-hosted RAG web application**
accessed solely via a browser link on your intranet. No client installs — the
browser handles mic, speaker, and UI only.

Built for ~2,000 potential intranet users (20–50 concurrent requests),
deployed on a single LAN server with llama-swap serving:

| Role       | Model           | Default endpoint            |
|------------|-----------------|-----------------------------|
| LLM        | `qwen4-35b-a3b` | `http://127.0.0.1:11434/v1` |
| Embeddings | `embed-bge-m3`  | `http://127.0.0.1:11434/v1` |
| Reranker   | `rerank-bge-m3` | `http://127.0.0.1:11434/v1` |

Any OpenAI-compatible server works (llama-server, vLLM, SGLang, gateways) —
just change the `.env` URLs. The privacy badge flips to
**CLOUD API — EXCERPTS SENT** automatically when an endpoint leaves the LAN.

## Documentation

| Doc | Contents |
|-----|----------|
| [docs/USER_GUIDE_FIELD_CLIENT.md](docs/USER_GUIDE_FIELD_CLIENT.md) | **For everyone:** dead-simple instructions to open Kira, ask questions, and check sources |
| [docs/USER_GUIDE_MAIN_CLIENT.md](docs/USER_GUIDE_MAIN_CLIENT.md) | **For the kiosk admin:** dead-simple instructions to load documents, update forms, and keep Kira running |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System diagram, RAG pipeline internals, ingestion, storage, failure/degradation matrix, privacy model, frontend design |
| [docs/API.md](docs/API.md) | Full endpoint reference with request/response examples + `/ws/voice` protocol |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Every `.env` variable, retrieval tuning, privacy-mode logic |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Server install, systemd/launchd services, firewall, backups, troubleshooting |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Golden-set schema, metrics, tuning workflow |
| [docs/SPECS.md](docs/SPECS.md) | Hardware tiers (pilot / department / org), client requirements, feature-option matrix |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Step 2 (voice), Step 3 (scale), Step 4 (See & Tutor), Step 5 (Avatar) plans + R&D pipeline |

## Quick start

```bash
cd kira-rag-server
python3.12 -m venv .venv            # Python 3.11+ required
.venv/bin/pip install -r requirements.txt
cp .env.example .env                # adjust if needed
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8095
```

Then open `http://<server-ip>:8095` from any browser on the LAN (substitute
your server's LAN address, e.g. `http://192.168.1.50:8095`).

Health check:

```bash
curl -s http://127.0.0.1:8095/health
curl -sI http://127.0.0.1:8095/api/docs   # interactive API docs
curl -sI http://127.0.0.1:8095/           # frontend
```

## Layout

```
backend/
  main.py      FastAPI app: API + static frontend, watched docs/drop/ folder
  rag.py       Hybrid retrieval: chunking (1200/200) + BM25 + dense + RRF + rerank
  routing.py   data/forms_routing.json exact lookup + RAG context injection
  config.py    .env-driven settings (llama-swap defaults for localhost)
frontend/
  index.html / app.js / style.css   Two-pane UI, citations drawer, privacy badge
data/
  forms_routing.json   Structured form routing sidecar (STD 215 public sample)
  index/               On-disk vector-store snapshot (auto-created)
docs/
  *.md                 Project documentation (see table above)
  drop/                Drop PDF/MD/TXT here — auto-indexed within ~15 s
eval/
  golden_set.json      Placeholder golden set (3 entries — replace with real Q&A)
  run_eval.py          Retrieval precision + citation accuracy scorer
```

## What works in v0.1

- **Text chat** with hybrid RAG (BM25 + `embed-bge-m3` dense + `rerank-bge-m3`
  rerank, fused with Reciprocal Rank Fusion). If the embeddings/reranker
  endpoints are down, retrieval degrades gracefully to BM25-only.
- **PDF / MD / TXT upload & indexing** via the right-pane Upload button,
  `POST /api/documents`, or the watched `docs/drop/` folder.
  Structure-aware parsing: PDF pages, Markdown headings, plain text;
  1,200-char chunks with 200-char overlap.
- **Inline citations** `[1]`, `[2]` in answers (clickable, open the verbatim
  source in the right drawer) and a strict refusal contract when the answer
  is not in the retrieved sources (temperature clamped to 0.0–0.2).
- **Forms routing**: exact lookup on `form_id` / name / keywords
  (try **“STD 215”**), injected into the RAG context verbatim and rendered
  in the Form Routing drawer.
- **Privacy badge**: `LOCAL ONLY` (green) vs `CLOUD API — EXCERPTS SENT`.

## Voice (stubbed for Step 2)

`/ws/voice` exposes clean JSON hooks (`listen_start` → `audio_chunk` →
`listen_stop` → `stt_result`, and `speak` → `tts_begin`/`tts_audio`/`tts_done`).
The frontend's Voice toggle, hold-Spacebar push-to-talk, mic button, and
audio-reactive speaking ring are fully wired; only the Whisper STT and Piper
TTS backends are stubbed, so voice drops in during Step 2 with no UI changes.
Text + clickable citations work silently by default (open-plan-office safe).

## API overview

| Method   | Path                     | Purpose                                  |
|----------|--------------------------|------------------------------------------|
| GET      | `/health`                | Status, privacy mode, models, chunk count |
| GET      | `/api/config`            | Privacy mode + voice stub status          |
| POST     | `/api/chat`              | `{message}` → answer + citations + forms  |
| GET      | `/api/forms?q=`          | Forms routing lookup (empty q = all)      |
| POST     | `/api/documents`         | Upload PDF/MD/TXT (multipart `file`)      |
| GET      | `/api/documents`         | List indexed documents                    |
| DELETE   | `/api/documents/{name}`  | Remove a document from the index          |
| WS       | `/ws/voice`              | Voice hooks (stub in v0.1)                |
| GET      | `/api/docs`              | Interactive API documentation             |

## Eval

```bash
.venv/bin/python eval/run_eval.py --top-k 5
```

Scores retrieval precision (expected documents in top-k) and citation
accuracy (inline `[n]` markers + expected keywords; skipped if the LLM is
down). Replace the placeholder entries in `eval/golden_set.json` with real
intranet Q&A before tuning.

## Contributing

Contributions are welcome — bug reports, docs, eval entries, and code.
Start with [CONTRIBUTING.md](CONTRIBUTING.md) (dev setup, conventions, and
the "citation & refusal contract is sacred" rules). Please read the
[Code of Conduct](CODE_OF_CONDUCT.md); report vulnerabilities privately per
[SECURITY.md](SECURITY.md). Release history lives in [CHANGELOG.md](CHANGELOG.md).

**Good first issues:** `docker-compose.yml`, OCR for scanned PDFs,
ChromaDB/Qdrant adapter, Step 2 voice (Whisper/Piper behind the existing
`/ws/voice` protocol), more golden-set entries.

## License

MIT — see [LICENSE](LICENSE).

## Limitations (v0.1, deliberate)

- Vector store is in-process numpy with a JSON/NPY snapshot — fine for a
  single-node demo; swap in ChromaDB/Qdrant when the
  corpus or concurrency grows. Only `HybridIndex` needs replacing.
- No auth/SSO yet — LAN-only deployment assumed.
- Whisper STT / Piper TTS are stubbed (Step 2).