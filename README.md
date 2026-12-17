# AI YouTube Studio

A local-first, **zero-cost**, autonomous YouTube channel management and video production operating system engineered specifically for Windows laptops with **4 GB VRAM** (verified on Intel Core i7-10850H, 32 GB RAM, NVIDIA Quadro T2000 Max-Q 4 GB VRAM).

AI YouTube Studio operates completely independently of Google Antigravity, Docker, or paid cloud subscriptions.

## Key Capabilities

- **Official YouTube Channel Integration**: Secure Google OAuth 2.0 (Fernet-encrypted local tokens, minimal read-only scopes by default) + YouTube Data API v3 + YouTube Analytics API v2 + YouTube Studio CSV fallback (unlocking Impressions & CTR without fabricating missing data).
- **Comprehensive Channel Audit**: Evaluates branding, upload consistency, age-normalized video velocity, Shorts vs Long-Form, niche consistency, sequel/revival candidates, and category verdicts — strictly separating **Observed Facts** from **Hypotheses** with confidence ratings.
- **Intelligent Content Strategy Engine**: Automatic TF-IDF + K-Means video classification (never hardcodes a niche), configurable 12-factor Opportunity Score, ranked video ideas (`High Priority`, `Continue`, `Experiment`, `Reconsider`, `Low Priority`), and persistent editable **Channel Memory**.
- **Competitor Intelligence & Trend Discovery**: Tracks public competitor channels & Atom RSS feeds, detects content gaps and title patterns, and pulls public trend signals without ever claiming private competitor analytics.
- **Autonomous Content Calendar**: Goal-driven weekly/monthly plans across Long-Form & Shorts with status controls.
- **Automated Video Production Studio**: Research & fact-checking (`sources.json` manifest, GPU/Egyptian pricing & gaming lore rules) → Multilingual Script Writer (Egyptian Arabic `ar-EG`, Modern Standard Arabic `ar-SA`, English `en`) → Scene Planner (6 extensible templates) → Modular TTS (Edge Neural TTS, offline Windows SAPI, Piper, Manual upload) → Synchronized SRT Subtitles → FFmpeg NVENC/x264 Renderer with Ken Burns motion, Matplotlib data charts, Arabic RTL text reshaping, and background music ducking → Playable 1920×1080 MP4 & 1080×1920 Vertical Shorts.
- **Thumbnail Studio**: Generates 6 distinct 1280×720 thumbnail styles with Arabic RTL shaping and transparent readability heuristics (never misrepresented as predicted CTR).
- **Asset Library**: SHA-256 deduplicated visual/audio storage with license provenance & copyright risk flagging.
- **Automated QA & Publishing Gate**: FFprobe/FFmpeg stream, resolution, duration sync, black-frame, silence, clipping, SRT, source manifest, and license checks; explicit user approval required before uploading via official YouTube API.
- **Persistent Automation & Continuous Learning**: SQLite job queue with stage checkpoints & crash recovery, sequential 4 GB VRAM-safe execution, batch video production, Daily/Weekly/Monthly schedules, Emergency Stop, and 24h/7d/30d post-publish performance learning.
- **Modern Web Dashboard**: 12-module React + TypeScript + Tailwind UI with **Dark/Light Mode** and **English LTR / Arabic RTL**.

## Quick Start (Windows)

```bat
setup.bat
start.bat
```

`start.bat` launches the local FastAPI + React dashboard at `http://127.0.0.1:8765` (bound strictly to localhost). Stop anytime using `stop.bat`.

> **Storage Tip**: If your `C:` drive has limited free space, open **Settings → Storage Configuration** and point **Projects Storage Directory** to a larger drive (e.g., `E:\AIYouTubeStudio\projects`).

## Project Documentation

- [Architecture](ARCHITECTURE.md)
- [Implementation Roadmap](ROADMAP.md)
- [Hardware Compatibility & Resource Report](RESOURCE_REPORT.md)
- [Architecture Decisions](DECISIONS.md)
- [Known Issues & Limitations](KNOWN_ISSUES.md)
- [Development Progress](PROGRESS.md)
- [Test Report](TEST_REPORT.md)
- [Google OAuth & YouTube API Setup](docs/GOOGLE_OAUTH_SETUP.md)
- [Local AI Model Installation (4 GB VRAM)](docs/MODEL_INSTALLATION.md)
- [Automation & Scheduling Guide](docs/AUTOMATION_GUIDE.md)
- [Troubleshooting & User Manual](docs/TROUBLESHOOTING.md)
