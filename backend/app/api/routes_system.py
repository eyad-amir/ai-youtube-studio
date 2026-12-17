"""System, Hardware, Storage, Providers, Settings, and Backup routes."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.core.hardware import get_hardware_snapshot
from app.core.resource_manager import resource_manager
from app.database import db
from app.providers.registry import get_provider_catalog
from app.providers.tts import tts_provider

router = APIRouter(prefix="/api/system", tags=["system"])


class SettingsUpdate(BaseModel):
    updates: dict[str, Any]


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": "1.0.0", "zero_cost_mode": db.get_setting("zero_cost_mode", settings.zero_cost_mode)}


@router.get("/hardware")
def hardware() -> dict[str, Any]:
    active_prof = db.get_setting("performance_profile", settings.performance_profile)
    proj_dir_str = db.get_setting("projects_dir")
    proj_dir = Path(proj_dir_str) if proj_dir_str else settings.projects_dir
    snap = get_hardware_snapshot(active_profile=active_prof, projects_dir=proj_dir)
    snap["active_heavy_task"] = resource_manager.active_task
    snap["active_model"] = resource_manager.active_model
    return snap


@router.get("/providers")
def providers() -> dict[str, Any]:
    return {
        "zero_cost_mode": bool(db.get_setting("zero_cost_mode", settings.zero_cost_mode)),
        "providers": get_provider_catalog(),
        "voices": tts_provider.list_voices(),
    }


@router.get("/settings")
def get_settings() -> dict[str, Any]:
    defaults = {
        "zero_cost_mode": settings.zero_cost_mode,
        "performance_profile": settings.performance_profile,
        "max_cpu_threads": settings.max_cpu_threads,
        "min_free_disk_gb": settings.min_free_disk_gb,
        "projects_dir": str(settings.projects_dir),
        "assets_dir": str(settings.assets_dir),
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": settings.ollama_model,
        "automation_mode": settings.automation_mode,
        "require_publish_approval": settings.require_publish_approval,
        "max_daily_videos": settings.max_daily_videos,
        "ui_language": "en",
        "ui_theme": "dark",
        "pronunciation_dictionary": {},
    }
    saved = db.get_all_settings()
    defaults.update({k: v for k, v in saved.items() if k in defaults})
    defaults["require_publish_approval"] = True
    return defaults


@router.put("/settings")
def update_settings(body: SettingsUpdate) -> dict[str, Any]:
    if body.updates.keys() - (get_settings().keys() - {"require_publish_approval", "ollama_base_url", "zero_cost_mode"}):
        raise HTTPException(400, "Unknown or protected setting")
    # Never allow secrets to be stored in plain settings
    forbidden = {"google_client_secret", "refresh_token", "access_token", "password"}
    for k, v in body.updates.items():
        if k.lower() in forbidden:
            raise HTTPException(status_code=400, detail=f"Key '{k}' must be stored via encrypted credential endpoint.")
        if k in ("projects_dir", "assets_dir") and isinstance(v, str) and v.strip():
            if not Path(v).is_absolute() or v.startswith(("\\", "//")):
                raise HTTPException(400, "Use an absolute local storage path")
            Path(v.strip()).mkdir(parents=True, exist_ok=True)
        db.set_setting(k, v)
    return get_settings()


@router.post("/backup")
def create_backup() -> dict[str, Any]:
    path = db.backup()
    return {"backup_path": str(path), "size_kb": round(path.stat().st_size / 1024, 1)}


@router.post("/cleanup-cache")
def cleanup_cache() -> dict[str, Any]:
    return resource_manager.cleanup_temp_cache(max_age_hours=24)
