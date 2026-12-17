"""Tests for TF-IDF content clustering, opportunity scoring, competitors, calendar, and learning."""
from __future__ import annotations

from app.database import Database
from app.services.calendar_service import CalendarService
from app.services.channel_service import ChannelService
from app.services.competitor_service import CompetitorService
from app.services.learning_service import LearningService
from app.services.strategy_service import StrategyService


def test_strategy_clustering_and_recommendations(test_db: Database):
    cs = ChannelService(test_db)
    demo = cs.load_labeled_demo_channel()

    ss = StrategyService(test_db)
    cls_res = ss.classify_channel_videos(demo["channel_id"])
    assert cls_res["videos_classified"] == 14
    assert len(cls_res["clusters"]) >= 2

    recs = ss.generate_recommendations(demo["channel_id"], count=6)
    assert len(recs) >= 4
    assert all(0 <= r["opportunity_score"] <= 100 for r in recs)
    assert any(r["priority_tier"] in {"High Priority", "Continue"} for r in recs)

    updated = ss.update_recommendation_status(recs[0]["id"], "approved", "Great sequel angle")
    assert updated["status"] == "approved"


def test_competitors_calendar_and_performance_learning(test_db: Database):
    cs = ChannelService(test_db)
    demo = cs.load_labeled_demo_channel()

    comp_svc = CompetitorService(test_db)
    dash = comp_svc.add_competitor(
        name="Benchmark Lab",
        handle="@benchmarklab",
        subscriber_count=120000,
        topics=["Laptop Benchmarks", "GPU & PC Hardware"],
        channel_id=demo["channel_id"],
        sample_videos=[
            {"title": "RTX 4050 Laptop vs RTX 3060 Desktop", "views": 95000, "topic": "Laptop Benchmarks"},
        ],
    )
    assert len(dash["competitors"]) == 1
    assert any(g["topic"] == "Laptop Benchmarks" and g["covered_on_your_channel"] is False for g in dash["content_gaps"])

    cal = CalendarService(test_db).generate_calendar(horizon_days=21, goal="subscriber_growth", channel_id=demo["channel_id"])
    assert len(cal) >= 6

    learn = LearningService(test_db).run_cycle(demo["channel_id"])
    assert learn["evaluated_count"] >= 4
    assert all(r["auto_metadata_change_blocked"] is True for r in learn["results"])
