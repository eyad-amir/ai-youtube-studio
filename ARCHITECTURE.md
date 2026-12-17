# AI YouTube Studio — System Architecture

## 1. Architectural Pattern: Local-First Modular Monolith

AI YouTube Studio is engineered as a **local-first modular monolith** tailored for single-machine Windows execution (Intel Core i7-10850H, 32 GB RAM, NVIDIA Quadro T2000 Max-Q 4 GB VRAM) with zero mandatory cloud dependencies, zero mandatory paid APIs, and zero Docker overhead.

```text
+-----------------------------------------------------------------------+
|                  React + TypeScript + Tailwind UI                     |
|      Dark/Light Mode | English LTR & Arabic RTL | Recharts            |
|  12 Modules: Dashboard, Audit, Analytics, Strategy, Competitors,      |
|  Calendar, Studio, Thumbnails, Assets, Automation, Learning, Settings |
+----------------------------------+------------------------------------+
                                   | HTTP/JSON (localhost:8765)
+----------------------------------v------------------------------------+
|                      FastAPI Modular Backend                          |
|  +----------------------+  +-------------------+  +----------------+  |
|  | API Route Modules    |  | Core Engine       |  | Event Bus      |  |
|  | /api/system          |  | Hardware Monitor  |  | Event-Driven   |  |
|  | /api/channel         |  | Resource Manager  |  | Automation     |  |
|  | /api/strategy        |  | Fernet Security   |  | Triggers       |  |
|  | /api/studio          |  +-------------------+  +----------------+  |
|  | /api/thumbnails      |                                             |
|  | /api/assets          |  +---------------------------------------+  |
|  | /api/automation      |  | Replaceable Provider Layer            |  |
|  | /api/learning        |  | LLM (Ollama / Local Deterministic)    |  |
|  +----------+-----------+  | TTS (Edge TTS / Win SAPI / Piper/Man) |  |
|             |              | STT (Faster Whisper / Timed SRT)      |  |
|  +----------v-----------+  | YouTube (OAuth2 + Data/Analytics/CSV) |  |
|  | Specialized Agents   |  | Research (Wikipedia/RSS/Web + Verify) |  |
|  | & Domain Services    |  | Media (FFmpeg NVENC/x264 + Pillow/MPL)|  |
|  +----------+-----------+  +---------------------------------------+  |
+-------------+---------------------------------------------------------+
              |
+-------------v---------------------------------------------------------+
|          Persistent Local Storage (SQLite WAL + Project Dirs)         |
|  - data/studio.db (versioned migrations, encrypted OAuth credentials) |
|  - projects/<project_id>/ (research, script, audio, scenes, renders)  |
|  - assets/ (hashed deduplicated visual/audio library + licenses)      |
+-----------------------------------------------------------------------+
```

## 2. Specialized Agent & Service Boundaries

Agents are implemented as modular logical services invoked on demand (never keeping multiple AI models resident in RAM/VRAM):

1. **Channel Analyst (`channel_service.py`, `audit_service.py`)**: OAuth2 sync, YouTube Studio CSV fallback import, statistical normalization by age/format/duration, evidence-backed Channel Audit separating observed facts from hypotheses with confidence levels.
2. **Content Strategist (`strategy_service.py`, `calendar_service.py`)**: TF-IDF / K-Means content clustering (discovers real channel niches without hardcoding), 12-factor configurable Content Opportunity Score, priority classification (`High Priority`, `Continue`, `Experiment`, `Reconsider`, `Low Priority`), and goal-driven Content Calendar.
3. **Competitor Intelligence & Trend Researcher (`competitor_service.py`)**: Public-only competitor tracking, content gap detection, RSS/public trend signals — strictly never fabricating private competitor metrics.
4. **Research & Fact-Checker (`research.py`, `production_service.py`)**: Source collection with URLs, publication/retrieval dates, conflict & uncertainty flagging, GPU/tech spec/regional pricing rules, gaming lore vs theory tagging, mandatory `sources.json` manifest.
5. **Script Writer & Director (`llm.py`, `production_service.py`)**: Supports Egyptian Arabic (`ar-EG`), Modern Standard Arabic (`ar-SA`), and English (`en`), structured hooks, retention pacing, scene-level camera motion, overlays, transitions, and audio cues.
6. **Voice & Subtitle Engine (`tts.py`, `stt.py`)**: Modular TTS supporting Edge TTS (`ar-EG-SalmaNeural`, `ar-EG-ShakirNeural`, `ar-SA-*`, `en-US-*`), Windows SAPI offline TTS, Piper CLI, and manual audio upload; audio caching, pronunciation dictionary, silence/clipping checks, and synchronized SRT subtitle generation.
7. **Visual Asset Manager & Video Editor (`asset_service.py`, `video_renderer.py`)**: License-tracked asset library with SHA-256 deduplication; FFmpeg rendering engine with NVENC hardware detection & libx264 fallback, Ken Burns motion, animated specification/FPS charts via Matplotlib, Arabic reshaped text overlays, audio ducking & EBU R128 loudness normalization, 1920x1080 horizontal and 1080x1920 vertical Shorts.
8. **Thumbnail & SEO Studio (`thumbnail_service.py`, `production_service.py`)**: Pillow 1280x720 multi-style generator (Curiosity, Comparison, Cinematic, Minimalist, Character, Data) with Arabic shaping/bidi support and transparent heuristic scoring (never mislabeled as real CTR).
9. **Quality Assurance (`qa_service.py`)**: Automated `ffprobe` & audio/video verification (playability, resolution, duration sync, black frame detection, silence detection, audio clipping, subtitle timing, source manifest & asset license verification).
10. **Automation Orchestrator & Performance Learning (`automation_service.py`, `learning_service.py`, `publishing_service.py`)**: SQLite-backed persistent job queue with crash recovery, sequential GPU lock, daily/weekly/monthly schedules, batch production, Manual/Semi-Automatic/Autonomous modes, explicit publishing approval gate, and 24h/7d/30d post-publish performance learning loop.

## 3. Database Schema (SQLite WAL + Versioned Migrations)

Core tables managed via `backend/app/migrations/runner.py`:
- `schema_migrations` — applied migration versions
- `settings` — key/value system, hardware, storage, automation, and branding config
- `oauth_credentials` — Fernet-encrypted Google OAuth tokens & client secrets
- `channels` — connected YouTube channels (real vs labeled demo flag)
- `videos` — imported channel videos (metadata, duration, format, stats, API vs CSV source markers)
- `video_analytics` — time-series / snapshot analytics (impressions, CTR, retention, demographics, revenue when available)
- `channel_audits` — saved structured audit reports
- `channel_memory` — editable persistent preferences, identity, successful/rejected patterns
- `content_recommendations` — ranked video opportunities with 12-factor breakdown & approval state
- `competitors` & `competitor_videos` — tracked public competitor channels & uploads
- `trends` — discovered emerging topics & channel relevance scores
- `calendar_entries` — scheduled content plans linked to goals and projects
- `projects` — video production projects, template, status, language, format, directory path, QA report
- `project_scenes` — scene-level timeline, narration, visual asset/chart spec, camera motion, durations
- `assets` — centralized asset library with SHA-256 hash, license, provenance, tags
- `thumbnails` — generated thumbnail variants, layout config, heuristic score breakdown, selection state
- `jobs` & `job_logs` — persistent background/batch job queue with checkpoints, retries, priority
- `automation_schedules` — daily/weekly/monthly cron jobs & last run timestamps
- `performance_snapshots` & `learning_lessons` — 24h/7d/30d evaluations and strategy adjustment history
- `publish_packages` — explicit approval workflow, synthetic content disclosure flags, upload status

## 4. Security & Privacy Boundaries

- Services bind strictly to `127.0.0.1` by default.
- OAuth secrets and refresh tokens are encrypted at rest with a locally generated Fernet key (`data/secrets/.keyfile`), never logged, never returned to frontend, and gitignored.
- External scraped/fetched text (web pages, transcripts, comments) is treated strictly as untrusted data and sanitized before prompt inclusion.
- Publishing to YouTube is gated by an explicit user approval record by default (`require_publish_approval = true`).
