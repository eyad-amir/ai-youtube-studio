"""Content Strategy, Classification, Competitor Intelligence, Trends, and Content Calendar routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database import db
from app.services.calendar_service import CalendarService
from app.services.competitor_service import CompetitorService
from app.services.strategy_service import StrategyService

router = APIRouter(prefix="/api/strategy", tags=["strategy"])
strategy_service = StrategyService(db)
competitor_service = CompetitorService(db)
calendar_service = CalendarService(db)


class RecommendationDecision(BaseModel):
    status: str
    feedback: str = ""


class WeightsUpdate(BaseModel):
    weights: dict[str, float]


class CompetitorCreate(BaseModel):
    name: str
    handle: str = ""
    url: str = ""
    subscriber_count: int = 0
    upload_freq_per_week: float = 0.0
    topics: list[str] = []
    notes: str = ""
    sample_videos: list[dict[str, Any]] = []


class CompetitorVideoCreate(BaseModel):
    title: str
    views: int
    topic: str = "General"
    duration_seconds: int = 600
    likes: int = 0
    comments: int = 0
    url: str = ""


class CalendarGenerate(BaseModel):
    horizon_days: int = 30
    goal: str = "subscriber_growth"
    long_form_per_week: int = 1
    shorts_per_week: int = 2


class CalendarEntryUpdate(BaseModel):
    updates: dict[str, Any]


@router.get("/weights")
def get_weights() -> dict[str, float]:
    return strategy_service.get_weights()


@router.put("/weights")
def put_weights(body: WeightsUpdate) -> dict[str, float]:
    return strategy_service.update_weights(body.weights)


@router.post("/classify")
def classify_videos() -> dict[str, Any]:
    try:
        return strategy_service.classify_channel_videos()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/recommendations/generate")
def generate_recommendations(count: int = 8) -> list[dict[str, Any]]:
    try:
        return strategy_service.generate_recommendations(count=count)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/recommendations")
def list_recommendations() -> list[dict[str, Any]]:
    return strategy_service.list_recommendations()


@router.patch("/recommendations/{rec_id}")
def decide_recommendation(rec_id: int, body: RecommendationDecision) -> dict[str, Any]:
    try:
        return strategy_service.update_recommendation_status(rec_id, body.status, body.feedback)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/competitors")
def get_competitor_dashboard() -> dict[str, Any]:
    return competitor_service.get_competitor_dashboard()


@router.post("/competitors")
def add_competitor(body: CompetitorCreate) -> dict[str, Any]:
    try:
        return competitor_service.add_competitor(**body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/competitors/{competitor_id}/videos")
def add_competitor_video(competitor_id: str, body: CompetitorVideoCreate) -> dict[str, Any]:
    return competitor_service.add_competitor_video(competitor_id, **body.model_dump())


@router.post("/competitors/{competitor_id}/fetch-rss")
def fetch_competitor_rss(competitor_id: str, youtube_channel_id: str) -> dict[str, Any]:
    return competitor_service.fetch_public_rss_videos(competitor_id, youtube_channel_id)


@router.delete("/competitors/{competitor_id}")
def delete_competitor(competitor_id: str) -> dict[str, Any]:
    return {"deleted": competitor_service.delete_competitor(competitor_id)}


@router.post("/trends/discover")
def discover_trends() -> list[dict[str, Any]]:
    try:
        return competitor_service.discover_trends()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/calendar")
def list_calendar() -> list[dict[str, Any]]:
    return calendar_service.list_entries()


@router.post("/calendar/generate")
def generate_calendar(body: CalendarGenerate) -> list[dict[str, Any]]:
    try:
        return calendar_service.generate_calendar(**body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/calendar/{entry_id}")
def update_calendar_entry(entry_id: int, body: CalendarEntryUpdate) -> dict[str, Any]:
    try:
        return calendar_service.update_entry(entry_id, body.updates)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/calendar/{entry_id}")
def delete_calendar_entry(entry_id: int) -> dict[str, Any]:
    return {"deleted": calendar_service.delete_entry(entry_id)}
