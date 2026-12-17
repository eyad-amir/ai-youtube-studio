"""Real End-to-End Video Production, Shorts Extraction, Arabic Thumbnails, Assets, QA & Automation tests."""
from __future__ import annotations

from pathlib import Path
from PIL import Image
import pytest

from app.database import Database
from app.providers.stt import validate_srt_file
from app.services.asset_service import AssetService
from app.services.automation_service import AutomationService
from app.services.production_service import ProductionService
from app.services.publishing_service import PublishingService
from app.services.qa_service import probe_media_streams
from app.services.shorts_service import ShortsService
from app.services.thumbnail_service import ThumbnailService


def test_end_to_end_video_and_shorts_production(test_db: Database):
    prod = ProductionService(test_db)
    proj = prod.create_project(
        topic="RTX 3060 12GB vs RX 6600 XT Value Guide",
        title="RTX 3060 vs RX 6600 XT Short Demo",
        category="GPU & PC Hardware",
        template="gpu_tech_comparison",
        format_type="long_form",
        language="en",
        fps=24,
    )

    # Use creator notes so test works identically offline and verifies source manifest
    prod.step_research(
        proj["id"],
        custom_notes=(
            "RTX 3060 features 12GB GDDR6 on a 192-bit bus with DLSS support.\n"
            "RX 6600 XT features 8GB GDDR6 and strong 1080p rasterization efficiency."
        ),
    )
    prod.update_script(
        proj["id"],
        "[HOOK]\nChoosing between RTX 3060 and RX 6600 XT comes down to VRAM versus raw value.\n\n"
        "[SPECS]\nThe RTX 3060 brings twelve gigabytes of video memory for modern textures and editing.\n\n"
        "[VERDICT]\nPick the twelve gigabyte card if you edit video or keep your GPU for three years.",
    )
    scenes = prod.step_plan_scenes(proj["id"])
    assert len(scenes) == 3

    # Force offline-safe local voice synthesis (Windows SAPI or synth fallback)
    voice_res = prod.step_generate_voice(proj["id"], provider="windows_sapi")
    assert Path(voice_res["audio_path"]).exists()
    assert voice_res["diagnostics"]["duration_sec"] >= 2.0

    # Render real playable 1920x1080 MP4
    render_res = prod.step_render_video(proj["id"])
    out_mp4 = Path(render_res["output_video_path"])
    assert out_mp4.exists()
    assert out_mp4.stat().st_size > 20_000

    # Verify structured project directory outputs
    pdir = Path(proj["project_dir"])
    for fname in ("script.txt", "sources.json", "scene_plan.json", "subtitles.srt", "timeline.json", "metadata.json", "quality_report.json", "final_video.mp4"):
        assert (pdir / fname).exists(), f"Missing expected project file: {fname}"

    probe = probe_media_streams(out_mp4)
    assert probe["playable"] is True
    assert probe["width"] == 1920 and probe["height"] == 1080
    assert probe["has_audio"] is True
    if "subtitle_duration_sec" in probe:
        assert probe["subtitle_duration_sec"] >= probe["audio_duration_sec"] - 1
    assert validate_srt_file(pdir / "subtitles.srt")["valid"] is True
    assert render_res["qa_report"]["passed"] is True

    # Test Publishing Approval Gate: must block upload before explicit approval
    pub = PublishingService(test_db)
    pkg = pub.prepare_package(proj["id"], privacy_status="private")
    assert pkg["approval_status"] == "pending_approval"
    with pytest.raises(ValueError, match="Explicit user approval"):
        pub.publish_to_youtube(proj["id"])
    approved = pub.approve_package(proj["id"])
    assert approved["approval_status"] == "approved"

    revised = pub.prepare_package(proj["id"], privacy_status="public")
    assert revised["approval_status"] == "pending_approval"
    assert revised["approved_at"] is None
    test_db.set_setting("require_publish_approval", False)
    with pytest.raises(ValueError, match="Explicit user approval"):
        pub.publish_to_youtube(proj["id"])

    pub.approve_package(proj["id"])
    original = out_mp4.read_bytes()
    out_mp4.write_bytes(original + b"changed")
    with pytest.raises(ValueError,match="Video changed"):
        pub.publish_to_youtube(proj["id"])
    out_mp4.write_bytes(original)
    with pytest.raises(ValueError,match="synchronized YouTube channel"):
        pub.publish_to_youtube(proj["id"])

    # Extract standalone 1080x1920 vertical Short from long-form project & render
    shorts = ShortsService(test_db)
    s_res = shorts.extract_short_from_project(proj["id"], render_now=True)
    short_mp4 = Path(s_res["render"]["output_video_path"])
    assert short_mp4.exists()
    s_probe = probe_media_streams(short_mp4)
    assert s_probe["width"] == 1080 and s_probe["height"] == 1920
    assert s_probe["has_audio"] is True


def test_arabic_thumbnails_and_asset_deduplication(test_db: Database, tmp_path: Path):
    prod = ProductionService(test_db)
    proj = prod.create_project(
        topic="أفضل كارت شاشة اقتصادي في مصر 2026",
        title="أفضل كارت شاشة في مصر 2026",
        category="GPU & PC Hardware",
        language="ar-EG",
    )
    ts = ThumbnailService(test_db)
    variants = ts.generate_variants_for_project(
        proj["id"],
        headline="أفضل كارت شاشة في مصر؟",
        subtext="مقارنة بالأرقام 2026",
    )
    assert len(variants) == 6
    for v in variants:
        p = Path(v["file_path"])
        assert p.exists()
        with Image.open(p) as im:
            assert im.size == (1280, 720)
        assert "NOT a predicted YouTube CTR" in v["heuristic_breakdown"]["disclaimer"]

    with pytest.raises(ValueError,match="Unknown thumbnail style"):
        ts.generate_variants_for_project(proj["id"],styles=["unrecognized"])
    again = ts.generate_variants_for_project(proj["id"],styles=[variants[0]["style"]])
    assert again[0]["file_path"] != variants[0]["file_path"]

    # Asset upload + SHA-256 duplicate detection + unknown license flagging
    assets = AssetService(test_db)
    sample_img = Path(variants[0]["file_path"])
    a1 = assets.register_file(sample_img, "broll_gpu.png", asset_type="image", tags=["gpu", "egypt"], license_type="user_owned")
    assert a1["duplicate_detected"] is False
    a2 = assets.register_file(sample_img, "broll_gpu_copy.png", asset_type="image", license_type="user_owned")
    assert a2["duplicate_detected"] is True
    assert a2["id"] == a1["id"]

    # Unknown license gets flagged as copyright risk
    other_img = Path(variants[1]["file_path"])
    a3 = assets.register_file(other_img, "unknown_src.png", asset_type="image", license_type="unknown")
    listed = assets.list_assets()
    u_item = next(x for x in listed if x["id"] == a3["id"])
    assert u_item["copyright_risk"] is True


def test_automation_job_persistence_and_crash_recovery(test_db: Database):
    auto = AutomationService(test_db)
    auto.initialize(start_worker=False)

    job = auto.enqueue_job("daily_automation", payload={}, priority=8)
    # Simulate an abrupt laptop power loss while job was running at checkpoint 'trends'
    test_db.execute("UPDATE jobs SET status = 'running', checkpoint_stage = 'trends' WHERE id = ?", (job["id"],))

    recovered = auto.recover_interrupted_jobs()
    assert recovered == 1
    reloaded = auto.get_job(job["id"])
    assert reloaded["status"] == "queued"
    assert reloaded["checkpoint_stage"] == "trends"

    # Pause, emergency stop, and resume controls
    st = auto.set_global_control("emergency_stop")
    assert st["emergency_stopped"] is True
    assert auto.get_job(job["id"])["status"] == "paused"
    st2 = auto.set_global_control("resume")
    assert st2["paused"] is False
