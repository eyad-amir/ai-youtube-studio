import time
import os

import pytest
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet

from app.core.security import CredentialVault
from app.main import app
from app.providers import tts
from app.providers.youtube import YouTubeProvider
from app.services.asset_service import AssetService
from app.services.channel_service import ChannelService
from app.services.audit_service import AuditService
from app.services.production_service import ProductionService
from app.services.strategy_service import StrategyService


def test_browser_boundaries():
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    assert (
        client.get(
            "/api/system/settings", headers={"host": "outside.invalid"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/channel/demo/load", headers={"origin": "https://outside.invalid"}
        ).status_code
        == 403
    )
    assert client.get("/api/missing").status_code == 404
    assert (
        client.put(
            "/api/system/settings",
            json={"updates": {"require_publish_approval": False}},
        ).status_code
        == 400
    )
    reply = client.get(
        "/api/channel/oauth/callback", params={"error": "<b>untrusted</b>"}
    )
    assert "untrusted" not in reply.text
    assert "script-src 'self'" in reply.headers["content-security-policy"]


def test_expired_state_and_refresh(test_db, monkeypatch):
    provider = YouTubeProvider(test_db)
    provider.save_client_config("local.apps.googleusercontent.com", "testing")
    provider._pending_flows["old"] = {"expires": time.monotonic() - 1}
    for state in ("old", "old", None, "unknown"):
        with pytest.raises(ValueError, match="state"):
            provider.complete_oauth_flow("invalid", state)
    assert not provider._pending_flows
    provider._store_token(
        dict(token="expired", refresh_token="test", expiry="2000-01-01T00:00:00")
    )
    from google.oauth2.credentials import Credentials

    def refresh(self, request):
        self.token = "renewed"
        self.expiry = None

    monkeypatch.setattr(Credentials, "refresh", refresh)
    assert provider.get_credentials().token == "renewed"
    assert provider.get_credentials().token == "renewed"


def test_existing_key_survives_wrapping(tmp_path):
    path = tmp_path / "vault"
    key = Fernet.generate_key()
    path.write_bytes(key)
    data = Fernet(key).encrypt(b'{"value":42}').decode()
    assert CredentialVault(path).decrypt_dict(data)["value"] == 42
    if os.name == "nt":
        assert path.read_bytes().startswith(b"DPAPI:") and key not in path.read_bytes()
    assert CredentialVault(path).decrypt_dict(data)["value"] == 42


def test_unavailable_speech_never_returns_tones(tmp_path, monkeypatch):
    monkeypatch.setattr(tts, "_synthesize_windows_sapi", lambda *a, **k: False)
    target = tmp_path / "missing.wav"
    with pytest.raises(RuntimeError, match="Speech synthesis failed"):
        tts.tts_provider.synthesize(
            "Missing voice test.", target, provider="windows_sapi"
        )
    assert not target.exists()


def test_bad_assets_rejected(test_db, tmp_path):
    path = tmp_path / "sample"
    path.write_bytes(b"invalid")
    for name in ["bad.svg", "bad.png"]:
        with pytest.raises((ValueError, OSError)):
            AssetService(test_db).register_file(path, name)
    assert not AssetService(test_db).list_assets()


def test_unknown_dates_and_durations(test_db):
    provider = YouTubeProvider(test_db)
    with pytest.raises(ValueError):
        provider.import_studio_csv("wrong,header\na,b")
    provider.import_studio_csv("Video title,Views\nAlpha,120\nBeta,100")
    provider.import_studio_csv("Video title,Views\nBeta,100\nAlpha,120")
    rows = ChannelService(test_db).get_videos("csv_channel_local")
    assert len(rows) == 2
    assert all(v["age_days"] is None and v["format"] == "unknown" for v in rows)
    assert (
        AuditService(test_db).run_audit("csv_channel_local")["category_verdicts"][0][
            "recommendation"
        ]
        == "Insufficient Data"
    )


def test_score_excludes_missing_metrics(test_db):
    service = StrategyService(test_db)
    assert (
        service._compute_opportunity_score(
            {"historical_performance": 80}, service.get_weights()
        )
        == 80
    )
    project = ProductionService(test_db)
    item = project.create_project(
        topic="GPU guide",
        title="GPU guide",
        category="Tech",
        template="gpu_tech_comparison",
    )
    project.update_script(
        item["id"],
        "[HOOK]\nWhat matters?\n\n[SPECS]\nCompare memory.\n\n[END]\nCheck the source.",
    )
    assert all(not s["chart_spec"] for s in project.step_plan_scenes(item["id"]))


def test_script_schema_retry_and_fallback(monkeypatch):
    from app.providers.llm import LLMProvider

    provider = LLMProvider()
    calls = []

    def generate(prompt, **kwargs):
        calls.append(kwargs["schema"])
        return {
            "used_provider": "ollama_local",
            "model": "fixture",
            "text": "bad"
            if len(calls) == 1
            else '{"script":"[HOOK] A sufficiently long introduction. [OUTRO] Done."}',
        }

    monkeypatch.setattr(provider, "generate", generate)
    draft = provider.generate_script("Camera", "en", "news", "short", [])
    assert len(calls) == 2 and draft["script"].startswith("[HOOK]")
    monkeypatch.setattr(
        provider,
        "generate",
        lambda *a, **k: {"used_provider": "ollama_local", "text": "bad"},
    )
    assert (
        provider.generate_script("Camera", "en", "news", "short", [])["provider"]
        == "local_deterministic"
    )


def test_worker_stops_and_retries(test_db, monkeypatch):
    from app.services.automation_service import AutomationService

    service = AutomationService(test_db)
    service.initialize(start_worker=False)
    job = service.enqueue_job("monthly_automation")
    failed = service.execute_job_now(job["id"])
    assert failed["status"] == "queued" and failed["error_message"]
    assert failed["checkpoint"]["retry_at"]
    service.update_job_control(job["id"], "cancel")
    assert service.execute_job_now(job["id"])["attempts"] == 1
    job = service.enqueue_job("monthly_automation")

    def pause():
        service.update_job_control(job["id"], "pause")

    monkeypatch.setattr(service.audit, "run_audit", pause)
    assert service.execute_job_now(job["id"])["status"] == "paused"


def test_backup_roundtrip(test_db, tmp_path):
    from app.database import Database

    test_db.set_setting("roundtrip", "اختبار")
    saved = test_db.backup(tmp_path / "safe")
    recovered = Database(tmp_path / "restored.db")
    recovered.restore(saved)
    assert recovered.get_setting("roundtrip") == "اختبار"
    assert list(recovered.fetch_one("PRAGMA integrity_check").values()) == ["ok"]


def test_batch_requires_approved_ideas(test_db):
    from app.services.automation_service import AutomationService

    ChannelService(test_db).load_labeled_demo_channel()
    service = AutomationService(test_db)
    idea = service.strategy.generate_recommendations()[0]["id"]
    assert service.enqueue_batch_projects([idea]) == []
    service.strategy.update_recommendation_status(idea, "approved")
    queued = service.enqueue_batch_projects([idea, idea], language="ar-EG")
    assert len(queued) == 1
    assert (
        service.production.get_project(queued[0]["project_id"])["language"] == "ar-EG"
    )
    with pytest.raises(ValueError):
        service.strategy.update_recommendation_status(idea, "approved")


def test_mock_youtube_pagination_and_analytics_failure(test_db, monkeypatch):
    from unittest.mock import MagicMock
    import googleapiclient.discovery

    service = YouTubeProvider(test_db)
    monkeypatch.setattr(service, "get_credentials", lambda: object())
    yt = MagicMock()
    yt.channels.return_value.list.return_value.execute.return_value = {
        "items": [
            {
                "id": "example",
                "snippet": {"title": "Fixture"},
                "contentDetails": {"relatedPlaylists": {"uploads": "playlist"}},
            }
        ]
    }
    yt.playlistItems.return_value.list.return_value.execute.side_effect = [
        {"items": [{"contentDetails": {"videoId": "a"}}], "nextPageToken": "next"},
        {"items": [{"contentDetails": {"videoId": "b"}}]},
    ]
    yt.videos.return_value.list.return_value.execute.return_value = {
        "items": [
            {"id": v, "snippet": {"title": v}, "statistics": {"viewCount": "42"}}
            for v in "ab"
        ]
    }
    analytics = MagicMock()
    analytics.reports.return_value.query.return_value.execute.side_effect = (
        TimeoutError("no connection")
    )
    monkeypatch.setattr(
        googleapiclient.discovery,
        "build",
        lambda name, *a, **k: yt if name == "youtube" else analytics,
    )
    result = service.sync_authenticated_channel()
    assert result["videos_imported"] == 2 and result["analytics_enriched"] == 0
    assert result["warnings"] and yt.playlistItems.return_value.list.call_count == 2
    data = ChannelService(test_db).get_analytics_overview("example")
    assert (
        data["kpis"]["watch_time_hours"] is None
        and data["kpis"]["subscribers_gained"] is None
    )
    assert data["channel"]["last_synced_at"]


def test_fixture_feed_cache_and_offline_trends(test_db, monkeypatch):
    import httpx
    from app.services.competitor_service import CompetitorService

    service = CompetitorService(test_db)
    ChannelService(test_db).load_labeled_demo_channel()
    cid = service.add_competitor("Feed test")["competitors"][0]["id"]
    feed = '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><entry><yt:videoId>sample</yt:videoId><title>Studio news</title><published>2026-01-01</published></entry></feed>'
    monkeypatch.setattr(
        httpx.Client,
        "get",
        lambda self, url: httpx.Response(
            200, request=httpx.Request("GET", url), text=feed
        ),
    )
    assert service.fetch_public_rss_videos(cid, "invalid")["imported"] == 0
    channel = "UC" + "a" * 22
    assert service.fetch_public_rss_videos(cid, channel)["imported"] == 1

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.Client, "get", offline)
    assert service.fetch_public_rss_videos(cid, channel)["cached"]
    assert service.discover_trends() == []
    assert service.get_competitor_dashboard()["content_gaps"] == []
