"""Transparent provider catalog enforcing zero-cost mode and documenting capabilities/limits."""
from __future__ import annotations

import importlib.util
import shutil
from typing import Any

import httpx

from app.config import settings
from app.core.hardware import find_ffmpeg_executable


def _ollama_status() -> dict[str, Any]:
    url = settings.ollama_base_url.rstrip("/") + "/api/tags"
    try:
        with httpx.Client(timeout=1.5) as client:
            r = client.get(url)
            if r.status_code == 200:
                models = [m.get("name", "") for m in r.json().get("models", [])]
                return {"available": True, "models": models}
    except Exception:
        pass
    return {"available": False, "models": []}


def get_provider_catalog() -> list[dict[str, Any]]:
    ollama = _ollama_status()
    has_edge_tts = importlib.util.find_spec("edge_tts") is not None
    has_whisper = importlib.util.find_spec("faster_whisper") is not None
    has_piper = bool(shutil.which("piper"))
    has_ffmpeg = bool(find_ffmpeg_executable())

    return [
        {
            "id": "ollama_local",
            "category": "llm",
            "name": "Ollama (Local Quantized LLM)",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": ollama["available"],
            "installed_models": ollama["models"],
            "recommended_models_4gb_vram": ["qwen2.5:3b", "qwen2.5:1.5b", "llama3.2:3b"],
            "license_notes": "MIT / Apache-2.0 / Model-specific open weights (verify per model).",
            "limitations": "Keep model <= 3B Q4_K_M on 4 GB VRAM; auto-unloaded after each call.",
        },
        {
            "id": "local_deterministic",
            "category": "llm",
            "name": "Local Deterministic Studio Engine",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": True,
            "license_notes": "Built-in zero-cost rule & template engine.",
            "limitations": "Structured rule-based generation; install Ollama for richer open-ended LLM prose.",
        },
        {
            "id": "edge_tts",
            "category": "tts",
            "name": "Microsoft Edge Neural TTS (Free)",
            "cost_tier": "free",
            "is_local": False,
            "requires_internet": True,
            "has_quota": True,
            "requires_credentials": False,
            "available": has_edge_tts,
            "egyptian_arabic_support": True,
            "voices": ["ar-EG-SalmaNeural", "ar-EG-ShakirNeural", "ar-SA-HamedNeural", "ar-SA-ZariyahNeural", "en-US-AndrewNeural", "en-US-AriaNeural"],
            "license_notes": "Third-party free service; subject to Microsoft availability and usage terms.",
            "limitations": "Requires internet access; fails over automatically to Windows SAPI if offline.",
        },
        {
            "id": "windows_sapi",
            "category": "tts",
            "name": "Windows SAPI Offline TTS",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": True,
            "egyptian_arabic_support": False,
            "license_notes": "Built-in Windows speech engine.",
            "limitations": "English offline out-of-the-box; Arabic requires Windows Arabic speech pack or Edge TTS/manual audio.",
        },
        {
            "id": "piper_local",
            "category": "tts",
            "name": "Piper Local Neural TTS",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": False,
            "egyptian_arabic_support": False,
            "license_notes": "Check the CLI version and each voice model license before use.",
            "limitations": "External CLI detected, adapter unavailable." if has_piper else "Adapter unavailable. Import a recording manually.",
        },
        {
            "id": "manual_audio",
            "category": "tts",
            "name": "Manual Voiceover Upload",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": True,
            "egyptian_arabic_support": True,
            "license_notes": "User-owned recording.",
            "limitations": "Highest authenticity for Egyptian Arabic narration.",
        },
        {
            "id": "faster_whisper",
            "category": "stt",
            "name": "Faster Whisper (Local STT)",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": has_whisper,
            "license_notes": "MIT license.",
            "limitations": "Optional install; studio falls back to deterministic sentence-aligned SRT timing when absent.",
        },
        {
            "id": "ffmpeg_renderer",
            "category": "video",
            "name": "FFmpeg + Pillow + Matplotlib Motion Graphics",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": has_ffmpeg,
            "license_notes": "LGPL/GPL FFmpeg binary, PIL/BSD Matplotlib.",
            "limitations": "Uses NVENC when supported on Quadro T2000, automatic CPU libx264 fallback.",
        },
        {
            "id": "youtube_official_api",
            "category": "youtube",
            "name": "YouTube Data & Analytics APIs (Official OAuth 2.0)",
            "cost_tier": "free",
            "is_local": False,
            "requires_internet": True,
            "has_quota": True,
            "requires_credentials": True,
            "available": True,
            "license_notes": "Google API Terms of Service; 10,000 daily quota units (free tier).",
            "limitations": "Impressions & CTR often require manual YouTube Studio CSV import.",
        },
        {
            "id": "youtube_studio_csv",
            "category": "youtube",
            "name": "YouTube Studio CSV Manual Import",
            "cost_tier": "free",
            "is_local": True,
            "requires_internet": False,
            "has_quota": False,
            "requires_credentials": False,
            "available": True,
            "license_notes": "User's own channel export.",
            "limitations": "Manual export from YouTube Studio Advanced Mode; unlocks Impressions, CTR, Returning Viewers.",
        },
        {
            "id": "public_research",
            "category": "research",
            "name": "Public Wikipedia / RSS / Web Fact Collector",
            "cost_tier": "free",
            "is_local": False,
            "requires_internet": True,
            "has_quota": False,
            "requires_credentials": False,
            "available": True,
            "license_notes": "CC BY-SA (Wikipedia) & public RSS feeds; all retrieved text treated as untrusted data.",
            "limitations": "Flags unverified or regional Egyptian pricing figures for human verification.",
        },
    ]
