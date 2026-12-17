"""Video Studio, Scene Editor, Voice, Thumbnails, Assets, Shorts, QA, and Publishing routes."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.security import validate_safe_filename
from app.database import db
from app.providers.tts import analyze_wav_audio, convert_to_wav
from app.services.asset_service import AssetService
from app.services.production_service import ProductionService
from app.services.publishing_service import PublishingService
from app.services.qa_service import QAService
from app.services.shorts_service import ShortsService
from app.services.thumbnail_service import THUMBNAIL_STYLES, ThumbnailService

router = APIRouter(prefix="/api/studio", tags=["studio"])
production_service = ProductionService(db)
asset_service = AssetService(db)
thumbnail_service = ThumbnailService(db)
shorts_service = ShortsService(db)
qa_service = QAService(db)
publishing_service = PublishingService(db)


class ProjectCreate(BaseModel):
    topic: str
    title: str | None = None
    category: str = "General"
    template: str = "educational_documentary"
    format_type: str = "long_form"
    language: str = "en"
    channel_id: str | None = None
    recommendation_id: int | None = None
    fps: int = Field(default=30, ge=12, le=60)


class ResearchPayload(BaseModel):
    custom_notes: str = ""


class ScriptPayload(BaseModel):
    script_text: str


class VoicePayload(BaseModel):
    provider: str = "auto"
    voice_name: str = ""
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class SceneUpdatePayload(BaseModel):
    updates: dict[str, Any]


class RenderPayload(BaseModel):
    bg_music_asset_id: str | None = None


class ThumbnailGeneratePayload(BaseModel):
    headline: str | None = None
    subtext: str = ""
    styles: list[str] | None = None
    brand_name: str = ""
    mascot_asset_id: str | None = None


class PublishPreparePayload(BaseModel):
    privacy_status: str = "private"
    scheduled_publish_at: str | None = None
    category_id: str = "28"


@router.get("/templates")
def list_templates() -> dict[str, Any]:
    return production_service.list_templates()


@router.get("/projects")
def list_projects() -> list[dict[str, Any]]:
    return production_service.list_projects()


@router.post("/projects")
def create_project(body: ProjectCreate) -> dict[str, Any]:
    return production_service.create_project(**body.model_dump())


@router.get("/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    try:
        return production_service.get_project(project_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/projects/{project_id}/research")
def run_research(project_id: str, body: ResearchPayload) -> dict[str, Any]:
    try:
        return production_service.step_research(project_id, custom_notes=body.custom_notes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/script/generate")
def generate_script(project_id: str, target_duration_sec: int = 120) -> dict[str, Any]:
    try:
        return production_service.step_generate_script(project_id, target_duration_sec=target_duration_sec)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/projects/{project_id}/script")
def update_script(project_id: str, body: ScriptPayload) -> dict[str, Any]:
    try:
        return production_service.update_script(project_id, body.script_text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/scenes/plan")
def plan_scenes(project_id: str) -> list[dict[str, Any]]:
    try:
        return production_service.step_plan_scenes(project_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/projects/{project_id}/scenes/{scene_id}")
def edit_scene(project_id: str, scene_id: int, body: SceneUpdatePayload) -> dict[str, Any]:
    try:
        return production_service.update_scene(project_id, scene_id, body.updates)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/scenes/{scene_id}/render")
def rerender_scene(project_id: str, scene_id: int) -> dict[str, Any]:
    try:
        return production_service.render_single_scene(project_id, scene_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/voice/generate")
def generate_voice(project_id: str, body: VoicePayload) -> dict[str, Any]:
    try:
        return production_service.step_generate_voice(
            project_id, provider=body.provider, voice_name=body.voice_name, speed=body.speed
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/voice/upload")
async def upload_manual_voice(project_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    try:
        proj = production_service.get_project(project_id)
        safe = validate_safe_filename(file.filename or "voice.wav")
        proj_dir = Path(proj["project_dir"])
        if Path(safe).suffix.lower() not in {".wav",".mp3",".m4a",".ogg"} or (file.size or 0) > 256 * 1024**2:
            raise ValueError("Upload up to 256 MiB of WAV, MP3, M4A or OGG audio")
        raw_path = proj_dir / "audio" / f"manual_{safe}"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        with raw_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        wav_path = proj_dir / "audio" / "voiceover.wav"
        convert_to_wav(raw_path, wav_path, normalize=True)
        return production_service.attach_narration(project_id, wav_path, {
            "audio_path": str(wav_path), "provider_used":"manual_audio",
            "voice_used":safe,"synthetic_disclosure":False,"diagnostics":analyze_wav_audio(wav_path)
        })
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/render")
def render_project(project_id: str, body: RenderPayload) -> dict[str, Any]:
    try:
        return production_service.step_render_video(project_id, bg_music_asset_id=body.bg_music_asset_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/produce-all")
def produce_all(project_id: str, custom_notes: str = "", voice_provider: str = "auto") -> dict[str, Any]:
    try:
        return production_service.run_full_pipeline(project_id, custom_notes=custom_notes, voice_provider=voice_provider)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/qa")
def run_qa(project_id: str) -> dict[str, Any]:
    try:
        return qa_service.run_qa(project_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/extract-short")
def extract_short(project_id: str, render_now: bool = False) -> dict[str, Any]:
    try:
        return shorts_service.extract_short_from_project(project_id, render_now=render_now)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/projects/{project_id}/export")
def export_project(project_id: str):
    try:
        zp = production_service.export_project_zip(project_id)
        return FileResponse(path=str(zp), filename=zp.name, media_type="application/zip")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/media/{project_id}/{subpath:path}")
def serve_project_media(project_id: str, subpath: str):
    proj = production_service.get_project(project_id)
    root = Path(proj["project_dir"]).resolve()
    target = (root / subpath).resolve()
    if root not in target.parents and target != root:
        raise HTTPException(status_code=403, detail="Invalid media path")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(path=str(target))


# --- Thumbnail Studio ---
@router.get("/thumbnails/styles")
def thumbnail_styles() -> dict[str, Any]:
    return THUMBNAIL_STYLES


@router.post("/projects/{project_id}/thumbnails/generate")
def generate_thumbnails(project_id: str, body: ThumbnailGeneratePayload) -> list[dict[str, Any]]:
    try:
        return thumbnail_service.generate_variants_for_project(project_id, **body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/thumbnails/{thumbnail_id}/select")
def select_thumbnail(thumbnail_id: int) -> dict[str, Any]:
    try:
        return thumbnail_service.select_thumbnail(thumbnail_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# --- Publishing Gate ---
@router.post("/projects/{project_id}/publish/prepare")
def prepare_publish(project_id: str, body: PublishPreparePayload) -> dict[str, Any]:
    try:
        return publishing_service.prepare_package(project_id, **body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/projects/{project_id}/publish")
def get_publish(project_id: str) -> dict[str, Any]:
    try:
        return publishing_service.get_package(project_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/projects/{project_id}/publish/approve")
def approve_publish(project_id: str) -> dict[str, Any]:
    try:
        return publishing_service.approve_package(project_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/publish/revoke")
def revoke_publish(project_id: str) -> dict[str, Any]:
    return publishing_service.revoke_approval(project_id)


@router.post("/projects/{project_id}/publish/upload")
def upload_to_youtube(project_id: str) -> dict[str, Any]:
    try:
        return publishing_service.publish_to_youtube(project_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# --- Asset Library ---
@router.get("/assets")
def list_assets(
    asset_type: str | None = None,
    category: str | None = None,
    search: str | None = None,
    collection_name: str | None = None,
) -> list[dict[str, Any]]:
    return asset_service.list_assets(asset_type=asset_type, category=category, search=search, collection_name=collection_name)


@router.post("/assets/upload")
async def upload_asset(
    file: UploadFile = File(...),
    asset_type: str = Form("image"),
    category: str = Form("general"),
    tags: str = Form(""),
    collection_name: str = Form("default"),
    license_type: str = Form("unknown"),
    source_url: str = Form(""),
    attribution: str = Form(""),
) -> dict[str, Any]:
    try:
        if not file.size or file.size > 2 * 1024**3:
            raise ValueError("Expected a nonempty asset up to 2 GiB")
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = Path(tmp.name)
        try:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            return asset_service.register_file(
                src_path=tmp_path,
                original_filename=file.filename or "asset.bin",
                asset_type=asset_type,
                category=category,
                tags=tag_list,
                collection_name=collection_name,
                license_type=license_type,
                source_url=source_url,
                attribution=attribution,
            )
        finally:
            tmp_path.unlink(missing_ok=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/assets/{asset_id}/file")
def get_asset_file(asset_id: str):
    row = db.fetch_one("SELECT file_path FROM assets WHERE id = ?", (asset_id,))
    if not row or not Path(row["file_path"]).exists():
        raise HTTPException(status_code=404, detail="Asset file not found")
    return FileResponse(path=row["file_path"])


@router.delete("/assets/{asset_id}")
def delete_asset(asset_id: str) -> dict[str, Any]:
    return {"deleted": asset_service.delete_asset(asset_id)}
