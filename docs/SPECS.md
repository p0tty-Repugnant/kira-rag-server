# Hardware & Deployment Specs

What each machine class needs to run Kira, and which features each tier
unlocks. Companion to [ROADMAP.md](ROADMAP.md). All model sizings are
estimates — verify against your actual llama-swap/model config before
buying hardware.

## How Kira runs (why the client barely matters)

Kira is **server-hosted**: every heavy component (LLM, embeddings,
reranker, STT, TTS, vision) runs on the LAN server. The browser is a thin
client — no installs, just a tab. A stock company-issued laptop from ~2018
is a *complete* client for every public feature. The spec question is
always about the **server**.

### Client requirements (any user's laptop)

| Feature | Client needs | Notes |
|---------|-------------|-------|
| Text chat + RAG | Any evergreen browser | Plain JS |
| Voice (PTT / hands-free) | Mic + speaker | 16 kHz mono up; processing is server-side |
| Screen share + tutor | Chrome / Edge / Firefox | `getDisplayMedia`; Safari is macOS-only with a limited picker |
| Avatar (VRM, lip-sync, eyes) | WebGL2 | A simple VRM runs on integrated graphics fine |
| Generated avatar (Step 5) | WebGL2; WebGPU optional | MediaPipe falls back to CPU |
| Webcam "eyes" | Webcam (optional) | Frames processed in-browser, never uploaded |

**"Crappy laptop" test** — company-issued Windows 10/11, i3/i5, 8 GB RAM,
Intel integrated graphics, 720p/1080p webcam: runs everything above. The
only meaningful client-side compute is avatar rendering (fine on iGPU) and
optional WebGPU Whisper (an *offload* option, not a requirement).

## Server tiers

Model sizing notes (estimates — verify):

- **LLM** `qwen4-35b-a3b` (name suggests a ~30–35B MoE with ~3B active):
  ~20 GB at Q4_K_M. MoE sparsity keeps CPU/hybrid inference practical;
  fully-in-VRAM is best.
- **embed-bge-m3 + rerank-bge-m3**: ~2–4 GB combined.
- **Whisper** (faster-whisper, int8): small ~0.5 GB, medium ~1.5 GB,
  large-v3 ~3 GB. CPU fine for small; GPU for concurrency.
- **Piper TTS**: trivial — under 1 GB RAM, near-real-time on any core.

### Tier S — Pilot (no GPU required)

- 8-core Xeon/Ryzen, 32 GB RAM, no GPU (or any spare).
- LLM Q4 in RAM/hybrid (~8–15 tok/s expected); embed+rerank on CPU;
  Whisper small on CPU (queued); Piper on CPU.
- Unlocks: text RAG + citations ✅ · forms routing ✅ · voice ✅ (~5–10
  concurrent) · vision ⚠️ (needs a VL model; slow) · avatar ✅
  (client-side).
- Good for: one-team pilot, eval runs, demo days.

### Tier M — Department (16 GB VRAM class)

- 8–16-core Xeon/Ryzen workstation or server, 32 GB RAM, 16 GB VRAM
  (RTX A4000 / 4060 Ti 16 / V100 16 class).
- embed + rerank + Whisper fully in VRAM; LLM Q4 GPU+CPU hybrid (the ~3B
  active params keep hybrid fast; ~15–25 tok/s expected).
- Unlocks: everything Tier S, plus vision ✅ at practical speed, voice
  ~10–25 concurrent with queueing, screen-share tutor ✅.
- Good for: one department; 20–50 casual users. Also useful for
  verifying features at real deployment scale before rollout.

### Tier L — Org (96 GB VRAM / 128 GB RAM class)

- Server-class Xeon, 128 GB RAM, 96 GB VRAM (multi-GPU, e.g. 2×48 GB).
- LLM fully in VRAM at Q8/FP8 — or a 70B-class Q4 (~40 GB) for higher
  answer quality; Whisper large-v3 batched in VRAM; embed/rerank/Piper
  trivial.
- Unlocks: everything, at 20–50+ concurrent *and* speed; headroom for
  bigger models, more voices, higher-quality STT.
- Good for: the full ~2,000-user intranet — the natural production server.

## Feature-option matrix

| Option | Tier S | Tier M | Tier L |
|--------|--------|-----------------|-----------------|
| Text RAG + citations | ✅ | ✅ | ✅ |
| Forms routing (verbatim) | ✅ | ✅ | ✅ |
| Voice push-to-talk | ✅ low conc. | ✅ | ✅ |
| Hands-free + barge-in | ✅ | ✅ | ✅ |
| Vision chat (image uploads) | ⚠️ slow | ✅ | ✅ fast |
| Screen share + tutor | ⚠️ | ✅ | ✅ |
| Avatar (VRM + lip-sync + eyes) | ✅ | ✅ | ✅ |
| Generated avatar (on-device) | ✅ | ✅ | ✅ |

## OS & serving notes

- Linux (systemd) or macOS; any OpenAI-compatible server works
  (llama-server, llama-swap, vLLM, SGLang) — see README.
- `docker-compose.yml` turnkey hosting is planned under Step 3.
- Privacy badge flips to **CLOUD API — EXCERPTS SENT** automatically when
  any endpoint leaves the LAN; for workplace/screen-share use, keep vision
  local or require explicit opt-in.