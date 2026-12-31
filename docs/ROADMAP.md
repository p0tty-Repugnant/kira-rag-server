# Roadmap

> **R&D pipeline**: new features are built and tested in the private kiosk
> repo (the R&D test ground) first, then ported here once working. Steps
> below reference their R&D source where one exists — the port is usually
> smaller than the original build, because the hard problems are already
> solved and tested there.

## v0.1 (shipped)

- Text chat with hybrid RAG (BM25 + dense + RRF + rerank), inline citations,
  strict refusal contract.
- PDF/MD/TXT upload + watched `docs/drop/` ingestion.
- Forms routing sidecar (`data/forms_routing.json`, STD 215 public sample).
- Two-pane silent-by-default UI, privacy badge, push-to-talk scaffolding.
- Eval starter (golden set + precision/citation scorer).
- Voice stubs on a final WebSocket protocol.

## Step 2 — Voice (Whisper STT + Piper TTS)

The `/ws/voice` protocol and all frontend wiring already exist; only the
server branches are stubbed.

- **STT**: pipe `audio_chunk` frames from the browser (MediaRecorder /
  PCM chunks) to a Whisper endpoint; emit `stt_result` with a real
  `transcript`. The frontend already auto-sends transcripts as chat messages.
- **TTS**: on `speak`, stream Piper audio as `tts_audio` frames
  (`chunk_b64`); frontend plays them through Web Audio and feeds playback
  amplitude into the existing speaking-ring animation (currently a sine
  pulse stub).
- Suggested home: a small `backend/voice.py` module imported by `main.py`,
  keeping the WS handler thin.
- Portrait: swap the placeholder SVG for the approved static PNG (still
  100% client-side).
- **Security**: add an Origin allowlist check on `/ws/voice` (CSWSH) before
  real audio/transcripts flow — the v0.1 stub carries no secrets, but Step 2
  will.
- **R&D status: complete (private kiosk).** `backend/voice.py` already
  implements this step: Whisper STT (16 kHz mono, lazy-imported,
  server-side resampling), Piper TTS streaming sentence-by-sentence as
  base64 WAV with a 30 Hz RMS lip-sync envelope, energy-gate wake-word
  stub, graceful degradation to the stub protocol when models/voices are
  absent, and the `_ws_reject_reason` CSWSH guard. Its message types match
  this repo's `/ws/voice` protocol 1:1 — Step 2 is a port, not a design.
- **Beyond the private baseline (new here)**: client-side VAD turn-taking
  and **barge-in** (user speaks over Kira → playback flushes + a
  `speak_cancel` message to the server) for hands-free "fully
  interactive" mode. Also measure STT placement under load before
  committing: server-side `faster-whisper` (ports as-is) vs client-side
  WebGPU Whisper (zero server load, audio never leaves the browser) —
  decide with the eval harness at 20–50 concurrent.

## Step 3 — Hardening & scale (toward ~2,000 users / 20–50 concurrent)

- **Vector store**: migrate `HybridIndex` internals to ChromaDB or Qdrant
  (interface preserved); enables multi-worker uvicorn.
- **docker-compose.yml** + `.env` for turnkey hosting.
- **Auth/SSO**: v0.1 assumes LAN-only; add intranet auth before wider rollout.
- **Ingestion**: inotify instead of 15 s polling; OCR for scanned PDFs;
  per-user local document mode (user docs stay on the host server unless a
  cloud API is explicitly enabled).
- **Eval**: LLM-as-judge faithfulness, refusal-precision entries, CI hook.

## Step 4 — See & Tutor (screen share + vision; R&D: private 4b/4c + vision routing)

User shares a window/screen; Kira reads it and tutors. The flagship fit
for a forms/approvals corpus: *"I'm looking at this form — walk me
through it."*

- **Capture**: `getDisplayMedia` full/window/region picker + client-side
  crop (port of private 4b). Browser-native → the "no client installs"
  constraint holds.
- **Ingest**: `/ws/vision` binary-JPEG stream with change detection (port
  of private 4c). Documents are static → event-driven bursts + 2 s
  heartbeat = a few KB per couple of seconds, not a video stream.
- **Understand**: vision routing with fallback + privacy-badge flip (port
  of private `llm.py`). Requires a vision-capable (VL) model on the server
  — see SPECS.md tiers.
- **Ground**: two document modes. (1) *In-corpus*: retrieve + FormsRouter
  verbatim lookup, answer under the existing strict-citation/refusal
  contract. (2) *Live*: the model reads the screen and answers from what
  it sees, then offers **"Want me to remember this?"** → explicit
  ingestion (`POST /api/documents` / Step 3 per-user local document mode —
  never the shared corpus by default).
- **Tutor persona**: inject "what Kira currently sees" into the chat
  context so follow-ups work ("…and what do I attach to that?");
  walk-me-through mode, field-by-field guidance, check-understanding
  questions, Socratic prompts for training.
- **Privacy rules (workplace-grade)**: user-initiated only (button +
  always-visible browser share bar); visible "Kira sees your screen"
  status; frames ephemeral (in-memory ring only) and ingestion a
  deliberate act; server-side ALL OFF kill; CSWSH guard on `/ws/vision`;
  cloud vision fallback flips the privacy badge and defaults OFF for
  workplace documents.
- **R&D status: capture + ingest complete (private kiosk).** Private 4b
  (capture scope: full/window/region + rect overlay) and 4c (`/ws/vision`:
  consent-gated, change-detected frame stream with rate/size caps and an
  in-memory ring) are implemented and tested there — the ports above are
  reference ports, not designs. Private 4d also produced a commentary loop
  over the same pipe (spontaneous one-or-two-sentence spoken reactions under
  a SILENT contract, reusing the voice pipeline + avatar lip-sync) — a
  candidate for this step's live mode or Step 5 presence when ported.
- **Depends on**: Step 2 (voice for interactive tutoring), a VL model,
  Step 3 per-user document mode (ingestion space).

## Step 5 — Avatar & presence (R&D: private Step 3 `companion.js`)

A face that looks back, lip-syncs, and can be made to feel like *yours*.

- **Three tiers**: (1) default generic Kira — polished, generically
  likeable; (2) generated "looks like you" — 100% on-device; (3) custom
  VRM upload — makers keep the full VRM path, file never leaves the
  machine.
- **Port**: three.js + @pixiv/three-vrm renderer, MediaPipe Face
  Landmarker eyes/gaze (vendored, frames processed in-browser only),
  blendshape lip-sync driven by the Step 2 TTS RMS envelope, gamepad
  emotes.
- **Generated-avatar design rules (settled)**: *stylized resemblance, not
  photorealistic cloning* — vibe-match (skin tone, face shape, hair,
  glasses) reads as "for me"; a doppelgänger reads as surveillance.
  One-time **optional** on-device scan → extract parameters → **discard
  raw frames immediately** → store only slider/preset values locally
  (IndexedDB). Auto-fill is a suggestion; manual pickers are the source of
  truth; preview → tweak → confirm, with an always-available default
  fallback; never auto-saved. MVP path: scan → attribute tags → suggest 3
  preset avatars → pick & tweak. Skin-tone/hair extraction must be
  bias-tested across Fitzpatrick types before shipping.
- **Privacy**: nothing biometric ever leaves the browser; no images or
  landmark data stored server-side. "Your face never leaves this device"
  is a marketed feature, not just an implementation detail.

## Standing constraints

- Stay self-contained: no coupling with unrelated projects; this repo must
  work standalone.
- R&D pipeline: features are proven in the private kiosk first, then
  ported here (note at top); ports reference their R&D source.
- Thin client stays thin: every feature must run from a browser tab on a
  stock company laptop — see SPECS.md for the machine tiers.
- Public baseline documents only by default; user documents remain local.
- No client-side installs — browser handles mic, speaker, UI only.
- Zero heavy GPU load on the web server: portrait/ring are client-side.