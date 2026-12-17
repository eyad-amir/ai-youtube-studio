# AI YouTube Studio — Architecture Decisions Log

## ADR-001: Modular Monolith with SQLite WAL over Microservices/Docker
- **Context**: Single Windows laptop with 32 GB RAM and only 6.39 GB free on `C:`.
- **Decision**: Build a single FastAPI backend serving both REST APIs and the compiled React SPA, backed by SQLite in WAL mode with versioned SQL migrations.
- **Consequences**: Zero Docker overhead, minimal disk footprint, instant startup via `start.bat`, crash-safe persistent queues, and full independence from Antigravity.

## ADR-002: Lightweight Virtual Environment (`--system-site-packages`)
- **Context**: System Python 3.13 already includes PyTorch, FastAPI, Pandas, Scikit-learn, Pillow, Matplotlib, Cryptography, and Google API Client; `C:` has only 6.39 GB free.
- **Decision**: Create `.venv` with `--system-site-packages` and install only lightweight missing packages (`imageio-ffmpeg`, `edge-tts`, `google-auth-oauthlib`, `arabic-reshaper`, `python-bidi`, `apscheduler`).
- **Consequences**: Saves >2.5 GB of duplicate wheels on `C:` while keeping project dependencies isolated and reproducible via `backend/requirements.txt`.

## ADR-003: Zero-Cost First Provider Abstraction with Graceful Offline Fallbacks
- **Context**: No mandatory paid APIs, and Ollama / internet services may not always be installed or reachable.
- **Decision**: Every capability (LLM, TTS, STT, Research, Media, YouTube) sits behind a provider interface registered in `providers/registry.py` with explicit metadata (`is_local`, `requires_internet`, `has_quota`, `requires_credentials`, `cost_tier`, `license_notes`). When Ollama or Edge TTS is unavailable, the system falls back gracefully to deterministic local generation / Windows SAPI offline TTS and never silently switches to a paid API.

## ADR-004: Motion Graphics & Data Visualization via Pillow + Matplotlib + FFmpeg
- **Context**: 4 GB VRAM makes local AI video diffusion impractical and slow.
- **Decision**: Generate high-clarity 1080p visual scenes, animated charts (FPS/spec/price bars, timelines, comparisons), dynamic Ken Burns zoom/pan, Arabic RTL shaped text overlays, and smooth crossfades programmatically via Pillow + Matplotlib + FFmpeg (`h264_nvenc` / `libx264`).
- **Consequences**: Produces sharp, broadcast-clean, fast-rendering original videos on the Quadro T2000 / i7-10850H without VRAM exhaustion.

## ADR-005: Strict Fact vs Hypothesis Separation & Publishing Approval Gate
- **Context**: YouTube Analytics API does not expose all Studio metrics (e.g., Impressions/CTR require CSV export or Reporting API), and autonomous uploading carries channel risk.
- **Decision**: Every audit finding tags `evidence_type` (`observed_fact` vs `hypothesis`), `data_source` (`youtube_api`, `studio_csv`, `demo_sample`), and `confidence`. Publishing is locked behind an explicit approval state (`approved_for_publish`) by default.
