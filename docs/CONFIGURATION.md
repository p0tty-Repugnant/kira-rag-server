# Configuration

All settings come from environment variables, loaded once at startup from a
`.env` file in the project root (copy `.env.example`). Every variable has a
working default — `.env` is optional for a same-machine llama-swap setup.

## Server

| Variable | Default | Notes |
|----------|---------|-------|
| `KIRA_HOST` | `0.0.0.0` | Bind address. Keep `0.0.0.0` for LAN access. |
| `KIRA_PORT` | `8095` | Port. Change if 8095 is taken. |
| `KIRA_MAX_UPLOAD_MB` | `100` | Max upload size per document. Bodies are streamed in 1 MiB chunks; oversized uploads get `413`. |
| `KIRA_ALLOWED_ORIGINS` | _(empty)_ | Extra comma-separated origins allowed to open `/ws/voice` (for example `https://kira.example.com` behind a reverse proxy). Same-host and loopback origins are always allowed; other origins are rejected during the WebSocket handshake. |

## LLM (OpenAI-compatible chat completions)

| Variable | Default | Notes |
|----------|---------|-------|
| `KIRA_LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Your llama-swap. Any OpenAI-compatible server works (llama-server, vLLM, SGLang, gateway). |
| `KIRA_LLM_API_KEY` | `local` | Sent as `Bearer` token; most local servers ignore it. |
| `KIRA_LLM_MODEL` | `qwen4-35b-a3b` | Must match a model registered in llama-swap. |
| `KIRA_LLM_TEMPERATURE` | `0.1` | **Clamped to 0.0–0.2** by the citation contract regardless of this value. |

## Embeddings

| Variable | Default | Notes |
|----------|---------|-------|
| `KIRA_EMBEDDINGS_BASE_URL` | `http://127.0.0.1:11434/v1` | |
| `KIRA_EMBEDDINGS_API_KEY` | `local` | |
| `KIRA_EMBEDDINGS_MODEL` | `embed-bge-m3` | |
| `KIRA_EMBEDDINGS_DIM` | `1024` | Must match the model's output dimension; used only for zero-padding when the endpoint is down at index time. |

## Reranker

| Variable | Default | Notes |
|----------|---------|-------|
| `KIRA_RERANKER_BASE_URL` | `http://127.0.0.1:11434/v1` | Server tries `POST {base}/rerank`, then `{base}/rerankings`; skips reranking gracefully if both fail. |
| `KIRA_RERANKER_API_KEY` | `local` | |
| `KIRA_RERANKER_MODEL` | `rerank-bge-m3` | |

## Retrieval tuning

| Variable | Default | Notes |
|----------|---------|-------|
| `KIRA_CHUNK_SIZE` | `1200` | Characters per chunk. |
| `KIRA_CHUNK_OVERLAP` | `200` | Characters shared between adjacent chunks. |
| `KIRA_BM25_CANDIDATES` | `20` | BM25 leg pool size (before RRF). |
| `KIRA_DENSE_CANDIDATES` | `20` | Dense leg pool size (before RRF). |
| `KIRA_RERANK_POOL` | `12` | RRF-merged candidates sent to the reranker. |
| `KIRA_TOP_K` | `5` | Final chunks passed to the LLM as `[1..k]` contexts. |

> Changing chunk settings does **not** re-index existing documents —
> re-upload them (or delete and drop them into `docs/drop/`) to apply.

## Privacy mode (automatic)

`privacy_mode` is computed, not configured:

- **`local`** — all three base URLs are loopback or RFC1918 IP literals
  (`127.0.0.1`, `localhost`, `192.168.*`, `10.*`, `172.16–31.*`) → green
  **LOCAL ONLY** badge. DNS hostnames are never treated as local (they can't
  be verified as private without a lookup), so the badge errs toward `cloud`.
- **`cloud`** — any URL points elsewhere → amber
  **CLOUD API — EXCERPTS SENT** badge.

Example — pointing at a cloud provider flips the badge with no code changes:

```ini
KIRA_LLM_BASE_URL=https://api.openai.com/v1
KIRA_LLM_API_KEY=sk-...
KIRA_LLM_MODEL=gpt-4o-mini
```

(Leave embeddings/reranker local if you only want the LLM in the cloud — the
badge still shows `cloud` because *some* endpoint is off-LAN, and document
excerpts will be sent there.)

## Paths (fixed, derived from project root)

| Path | Purpose |
|------|---------|
| `data/forms_routing.json` | Forms routing sidecar (no hot-reload over HTTP in v0.1 — restart after edits; the in-process `router.reload()` exists but isn't wired to an endpoint). |
| `data/index/` | Vector-store snapshot (`chunks.json`, `embeddings.npy`). Safe to delete to start fresh. |
| `docs/drop/` | Watched ingestion folder (15 s poll). |
| `frontend/` | Static files served at `/`. |
