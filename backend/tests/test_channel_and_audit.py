"""Tests for OAuth config, YouTube Studio CSV import, missing analytics, Channel Audit, and Memory."""
from __future__ import annotations

from app.database import Database
from app.providers.youtube import YouTubeProvider, parse_iso8601_duration
from app.services.audit_service import AuditService
from app.services.channel_service import ChannelService
from app.services.memory_service import MemoryService


def test_iso_duration_and_oauth_storage(test_db: Database):
    assert parse_iso8601_duration("PT12M34S") == 754
    assert parse_iso8601_duration("PT45S") == 45
    assert parse_iso8601_duration("PT1H2M3S") == 3723

    yt = YouTubeProvider(test_db)
    assert yt.get_oauth_status()["client_configured"] is False
    yt.save_client_config("test-client-id", "test-client-secret")
    st = yt.get_oauth_status()
    assert st["client_configured"] is True
    assert st["connected"] is False


def test_studio_csv_import_and_missing_metrics_transparency(test_db: Database):
    csv_sample = (
        "Content,Video title,Video publish time,Duration,Views,Watch time (hours),Subscribers,"
        "Impressions,Impressions click-through rate (%),Average view duration\n"
        "Total,,, ,30000,1200,400,250000,6.5,4:10\n"
        "vid1,RTX 3060 Benchmark Egypt 2026,2026-10-01,640,22000,980,340,180000,8.2,4:30\n"
        "vid2,Random Vlog Test,2026-10-15,520,1800,45,8,42000,2.9,1:40\n"
        "vid3,Quick GPU Tip #Shorts,2026-11-01,45,6200,75,52,,,0:38\n"
    )
    yt = YouTubeProvider(test_db)
    res = yt.import_studio_csv(csv_sample, channel_title="Real Creator Channel")
    assert res["rows_imported"] == 3
    assert res["videos_with_ctr"] == 2

    cs = ChannelService(test_db)
    overview = cs.get_analytics_overview(res["channel_id"])
    assert overview["is_demo"] is False
    assert overview["kpis"]["filtered_video_count"] == 3
    assert overview["kpis"]["avg_ctr_percent"] is not None
    # Verify Short with missing CTR did not fabricate a value
    short_vid = next(v for v in overview["videos"] if v["id"] == "vid3")
    assert short_vid["ctr_percent"] is None
    assert short_vid["format"] == "short"


def test_channel_audit_and_memory(test_db: Database):
    cs = ChannelService(test_db)
    demo = cs.load_labeled_demo_channel()
    assert demo["is_demo"] is True

    audit = AuditService(test_db).run_audit(demo["channel_id"])
    assert audit["sample_size_videos"] == 14
    assert len(audit["strengths"]) >= 1
    assert len(audit["category_verdicts"]) >= 3
    assert all(item["evidence_type"] in {"observed_fact", "hypothesis"} for item in audit["strengths"] + audit["weaknesses"])

    ms = MemoryService(test_db)
    m = ms.upsert_memory(demo["channel_id"], "creative", "tone", "direct and factual", "owner preference")
    assert m["value"] == "direct and factual"
    ctx = ms.retrieve_context(demo["channel_id"], "factual")
    assert len(ctx) >= 1
    assert ms.delete_memory(m["id"]) is True
