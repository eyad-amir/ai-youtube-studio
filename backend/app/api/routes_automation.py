"""Automation Center, Persistent Job Queue, Batch Production, and Performance Learning routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database import db
from app.services.automation_service import AutomationService
from app.services.learning_service import LearningService

router = APIRouter(prefix="/api/automation", tags=["automation"])
automation_service = AutomationService(db)
learning_service = LearningService(db)


class BatchQueuePayload(BaseModel):
    recommendation_ids: list[int]
    language: str = "en"
    voice_provider: str = "auto"


class JobCreatePayload(BaseModel):
    job_type: str
    project_id: str | None = None
    payload: dict[str, Any] = {}
    priority: int = 5


class JobControlPayload(BaseModel):
    action: str
    priority: int | None = None


class GlobalControlPayload(BaseModel):
    action: str
    mode: str | None = None


class ScheduleTogglePayload(BaseModel):
    enabled: bool


@router.get("/status")
def automation_status() -> dict[str, Any]:
    return automation_service.get_status()


@router.post("/control")
def global_control(body: GlobalControlPayload) -> dict[str, Any]:
    return automation_service.set_global_control(body.action, body.mode)


@router.get("/jobs")
def list_jobs(status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    return automation_service.list_jobs(status=status, limit=limit)


@router.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    try:
        return automation_service.get_job(job_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/jobs")
def enqueue_job(body: JobCreatePayload) -> dict[str, Any]:
    return automation_service.enqueue_job(body.job_type, body.payload, body.project_id, body.priority)


@router.post("/batch")
def enqueue_batch(body: BatchQueuePayload) -> list[dict[str, Any]]:
    return automation_service.enqueue_batch_projects(body.recommendation_ids, body.language, body.voice_provider)


@router.post("/jobs/{job_id}/control")
def control_job(job_id: str, body: JobControlPayload) -> dict[str, Any]:
    try:
        return automation_service.update_job_control(job_id, body.action, body.priority)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/schedules")
def list_schedules() -> list[dict[str, Any]]:
    return automation_service.list_schedules()


@router.patch("/schedules/{schedule_id}")
def toggle_schedule(schedule_id: str, body: ScheduleTogglePayload) -> dict[str, Any]:
    try:
        return automation_service.toggle_schedule(schedule_id, body.enabled)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/schedules/{schedule_id}/trigger")
def trigger_schedule(schedule_id: str) -> dict[str, Any]:
    try:
        return automation_service.trigger_schedule_now(schedule_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# --- Continuous Performance Learning ---
@router.get("/learning")
def get_learning_dashboard() -> dict[str, Any]:
    return learning_service.get_learning_dashboard()


@router.post("/learning/run-cycle")
def run_learning_cycle() -> dict[str, Any]:
    try:
        return learning_service.run_cycle()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/learning/evaluate/{video_id}")
def evaluate_video(video_id: str, interval_label: str = "7d") -> dict[str, Any]:
    try:
        return learning_service.evaluate_video_performance(video_id, interval_label=interval_label)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
