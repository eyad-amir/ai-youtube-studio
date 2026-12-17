"""Channel OAuth, YouTube Sync, Studio CSV Import, Analytics, Audit, and Channel Memory routes."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.database import db
from app.services.audit_service import AuditService
from app.services.channel_service import ChannelService
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/channel", tags=["channel"])
channel_service = ChannelService(db)
audit_service = AuditService(db)
memory_service = MemoryService(db)


class OAuthClientPayload(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str | None = None


class MemoryPayload(BaseModel):
    memory_type: str
    key: str
    value: Any
    notes: str = ""


@router.get("/oauth/status")
def oauth_status() -> dict[str, Any]:
    return channel_service.youtube.get_oauth_status()


@router.post("/oauth/client")
def save_oauth_client(body: OAuthClientPayload) -> dict[str, Any]:
    try:
        return channel_service.youtube.save_client_config(body.client_id, body.client_secret, body.redirect_uri)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/oauth/client-json")
async def upload_client_secret_json(file: UploadFile = File(...)) -> dict[str, Any]:
    try:
        raw = await file.read(16_777_217)
        if len(raw) > 16_777_216:
            raise ValueError("File exceeds 16 MiB")
        parsed = json.loads(raw.decode("utf-8"))
        return channel_service.youtube.save_client_secret_json(parsed)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/oauth/start")
def start_oauth(include_upload_scope: bool = False) -> dict[str, Any]:
    try:
        return channel_service.youtube.start_oauth_flow(include_upload_scope=include_upload_scope)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/oauth/callback", response_class=HTMLResponse)
def oauth_callback(code: str = "", state: str = "", error: str = "") -> str:
    if error:
        return f"<html><body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px'><h2>Google OAuth Canceled / Error</h2><p>Authorization canceled. Please retry.</p><a href='/' style='color:#38bdf8'>Return to AI YouTube Studio</a></body></html>"
    try:
        channel_service.youtube.complete_oauth_flow(code=code, state=state)
        return "<html><body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px'><h2>YouTube Account Connected Successfully!</h2><p>You can close this tab or return to AI YouTube Studio to sync your channel.</p><a href='/'>Return to Studio</a></body></html>"
    except Exception:
        return f"<html><body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:40px'><h2>OAuth Exchange Failed</h2><p>Request expired or invalid. Restart sign-in.</p><a href='/' style='color:#38bdf8'>Return to AI YouTube Studio</a></body></html>"


@router.post("/oauth/disconnect")
def disconnect_oauth(delete_channel_data: bool = False) -> dict[str, Any]:
    if delete_channel_data:
        raise HTTPException(400, "Disconnect preserves historical data")
    return channel_service.youtube.disconnect()


@router.post("/sync")
def sync_channel(max_videos: int = Query(50, ge=1, le=5000)) -> dict[str, Any]:
    try:
        res = channel_service.youtube.sync_authenticated_channel(max_videos=max_videos)
        channel_service.set_active_channel(res["channel_id"])
        audit = audit_service.run_audit(res["channel_id"])
        return {**res, "initial_audit_id": audit["audit_id"]}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...), channel_title: str = "My YouTube Channel") -> dict[str, Any]:
    try:
        raw = await file.read(16_777_217)
        if len(raw) > 16_777_216:
            raise ValueError("File exceeds 16 MiB")
        text = raw.decode("utf-8-sig", errors="replace")
        res = channel_service.youtube.import_studio_csv(text, channel_title=channel_title)
        channel_service.set_active_channel(res["channel_id"])
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/demo/load")
def load_demo_channel() -> dict[str, Any]:
    res = channel_service.load_labeled_demo_channel()
    audit_service.run_audit(res["channel_id"])
    return res


@router.get("/list")
def list_channels() -> list[dict[str, Any]]:
    return channel_service.list_channels()


@router.post("/active/{channel_id}")
def set_active_channel(channel_id: str) -> dict[str, Any]:
    try:
        return channel_service.set_active_channel(channel_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/analytics")
def get_analytics(
    channel_id: str | None = None,
    days: int | None = Query(default=None),
    fmt: str = Query(default="all"),
    category: str = Query(default="all"),
) -> dict[str, Any]:
    return channel_service.get_analytics_overview(channel_id=channel_id, days=days, fmt=fmt, category=category)


@router.post("/audit/run")
def run_audit(channel_id: str | None = None) -> dict[str, Any]:
    try:
        return audit_service.run_audit(channel_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/audit/latest")
def get_latest_audit(channel_id: str | None = None) -> dict[str, Any]:
    rep = audit_service.get_latest_audit(channel_id)
    if not rep:
        return {"has_audit": False, "report": None}
    return {"has_audit": True, "report": rep}


@router.get("/memory")
def get_memories(channel_id: str | None = None) -> list[dict[str, Any]]:
    ch = channel_service.get_active_channel(channel_id)
    if not ch:
        return []
    return memory_service.list_memories(ch["id"])


@router.post("/memory")
def upsert_memory(body: MemoryPayload, channel_id: str | None = None) -> dict[str, Any]:
    ch = channel_service.get_active_channel(channel_id)
    if not ch:
        raise HTTPException(status_code=400, detail="No active channel.")
    return memory_service.upsert_memory(ch["id"], body.memory_type, body.key, body.value, body.notes)


@router.delete("/memory/{memory_id}")
def delete_memory(memory_id: int) -> dict[str, Any]:
    return {"deleted": memory_service.delete_memory(memory_id)}
