"""Automated Quality Assurance (Technical, Content, and Audio verification)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from app.core.hardware import find_ffmpeg_executable, find_ffprobe_executable
from app.core.security import sha256_file
from app.database import Database, utc_now_iso
from app.providers.stt import validate_srt_file
from app.providers.tts import analyze_wav_audio


def probe_media_streams(video_path: Path) -> dict[str, Any]:
    """Probes rendered MP4 using ffprobe (or ffmpeg -i fallback) to verify streams, resolution & duration."""
    if not video_path.exists():
        return {"exists": False, "playable": False}
    fp = find_ffprobe_executable()
    if fp:
        try:
            out = subprocess.check_output(
                [fp, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(video_path)],
                text=True,
                timeout=30,
            )
            data = json.loads(out)
            streams = data.get("streams", [])
            subs = next((s for s in streams if s.get("codec_type") == "subtitle"), {})
            v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
            a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
            fmt = data.get("format", {})
            return {
                "exists": True,
                "playable": bool(v_stream),
                "width": int(v_stream.get("width", 0)) if v_stream else 0,
                "height": int(v_stream.get("height", 0)) if v_stream else 0,
                "video_codec": v_stream.get("codec_name") if v_stream else None,
                "has_audio": bool(a_stream),
                "subtitle_duration_sec": float(subs.get("duration") or 0),
                "audio_codec": a_stream.get("codec_name") if a_stream else None,
                "duration_sec": round(float(fmt.get("duration", 0.0)), 2),
                "video_duration_sec": round(float(v_stream.get("duration", fmt.get("duration", 0.0))), 2) if v_stream else 0.0,
                "audio_duration_sec": round(float(a_stream.get("duration", fmt.get("duration", 0.0))), 2) if a_stream else 0.0,
                "file_size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
            }
        except Exception:
            pass

    # Fallback: parse `ffmpeg -i` stderr when standalone ffprobe is absent (imageio-ffmpeg bundle)
    ff = find_ffmpeg_executable()
    if not ff:
        return {"exists": True, "playable": False, "error": "FFmpeg unavailable"}
    res = subprocess.run([ff, "-hide_banner", "-i", str(video_path)], capture_output=True, text=True, timeout=20)
    info_txt = res.stderr
    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info_txt)
    dur = 0.0
    if dur_m:
        dur = int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3))
    res_m = re.search(r"Video:\s*([a-zA-Z0-9_]+).*?(\d{3,4})x(\d{3,4})", info_txt)
    aud_m = re.search(r"Audio:\s*([a-zA-Z0-9_]+)", info_txt)
    return {
        "exists": True,
        "playable": bool(res_m and dur > 0),
        "width": int(res_m.group(2)) if res_m else 0,
        "height": int(res_m.group(3)) if res_m else 0,
        "video_codec": res_m.group(1) if res_m else None,
        "has_audio": bool(aud_m),
        "audio_codec": aud_m.group(1) if aud_m else None,
        "duration_sec": round(dur, 2),
        "video_duration_sec": round(dur, 2),
        "audio_duration_sec": round(dur, 2) if aud_m else 0.0,
        "file_size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
    }


def detect_black_and_silence(video_path: Path) -> dict[str, Any]:
    ff = find_ffmpeg_executable()
    if not ff or not video_path.exists():
        return {"black_segments": 0, "long_silence_segments": 0}
    res = subprocess.run(
        [
            ff, "-i", str(video_path),
            "-vf", "blackdetect=d=1.5:pix_th=0.10",
            "-af", "silencedetect=noise=-45dB:d=2.5",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )
    stderr = res.stderr
    black_hits = len(re.findall(r"black_duration:", stderr))
    silence_hits = len(re.findall(r"silence_duration:", stderr))
    return {"black_segments": black_hits, "long_silence_segments": silence_hits}


class QAService:
    def __init__(self, database: Database):
        self.db = database

    def run_qa(self, project_id: str) -> dict[str, Any]:
        proj = self.db.fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
        if not proj:
            raise ValueError(f"Project not found: {project_id}")

        project_dir = Path(proj["project_dir"])
        video_path = Path(proj["output_video_path"]) if proj.get("output_video_path") else (project_dir / "final_video.mp4")
        audio_path = Path(proj["audio_path"]) if proj.get("audio_path") else (project_dir / "audio" / "voiceover.wav")
        srt_path = Path(proj["subtitle_path"]) if proj.get("subtitle_path") else (project_dir / "subtitles.srt")

        checks: list[dict[str, Any]] = []
        blockers: list[str] = []
        warnings: list[str] = []

        def add_check(category: str, name: str, passed: bool, detail: str, severity: str = "blocker") -> None:
            checks.append({"category": category, "name": name, "passed": passed, "detail": detail, "severity": severity})
            if not passed:
                if severity == "blocker":
                    blockers.append(f"{name}: {detail}")
                else:
                    warnings.append(f"{name}: {detail}")

        # 1. Technical Video Checks
        probe = probe_media_streams(video_path)
        add_check("technical", "Video file exists & playable", bool(probe.get("playable")), f"Path: {video_path.name}, size: {probe.get('file_size_mb', 0)} MB")
        expected_w, expected_h = [int(x) for x in str(proj.get("resolution", "1920x1080")).split("x")]
        res_ok = probe.get("width") == expected_w and probe.get("height") == expected_h
        add_check("technical", "Expected resolution", res_ok, f"Actual {probe.get('width')}x{probe.get('height')} vs expected {expected_w}x{expected_h}")
        add_check("technical", "Audio track present", bool(probe.get("has_audio")), f"Codec: {probe.get('audio_codec') or 'none'}")

        dur_diff = abs(float(probe.get("video_duration_sec", 0)) - float(probe.get("audio_duration_sec", 0)))
        add_check("technical", "Audio/Video duration sync", dur_diff <= 2.5, f"Video {probe.get('video_duration_sec')}s vs Audio {probe.get('audio_duration_sec')}s (diff {dur_diff:.2f}s)")

        anomalies = detect_black_and_silence(video_path) if probe.get("playable") else {"black_segments": 0, "long_silence_segments": 0}
        add_check("technical", "No unintended long black frames", anomalies["black_segments"] == 0, f"Detected {anomalies['black_segments']} black segments >= 1.5s", severity="warning")
        add_check("audio", "No unexpected long silent sections", anomalies["long_silence_segments"] == 0, f"Detected {anomalies['long_silence_segments']} silent sections >= 2.5s", severity="warning")

        # 2. Audio Quality Checks
        wav_diag = analyze_wav_audio(audio_path)
        add_check("audio", "No significant audio clipping", not wav_diag.get("clipping_detected", False), f"Clipping ratio: {wav_diag.get('clipping_ratio', 0)}, RMS: {wav_diag.get('rms_dbfs', 'N/A')} dBFS", severity="warning")

        # 3. Subtitles
        srt_val = validate_srt_file(srt_path)
        add_check("technical", "Valid synchronized subtitles (SRT)", bool(srt_val.get("valid")), f"{srt_val.get('cue_count', 0)} cues; errors: {srt_val.get('errors', [])}", severity="warning")

        if "subtitle_duration_sec" in probe and srt_val.get("valid"):
            add_check("technical","Embedded captions reach the last scene",
                      probe["subtitle_duration_sec"] >= probe.get("audio_duration_sec",0)-1,
                      f"Subtitle duration {probe['subtitle_duration_sec']:.2f}s")

        # 4. Content & Compliance Checks
        sources = json.loads(proj.get("sources_json") or "[]")
        has_sources = len(sources) > 0
        has_unverified = any(s.get("reliability") == "unverified_draft" for s in sources)
        add_check("content", "Source manifest present (sources.json)", has_sources and any(s.get("reliability") != "unverified_draft" for s in sources), f"{len(sources)} sources documented", severity="blocker")
        add_check("content", "External/creator fact verification", not has_unverified, "Manifest supplied. Human claim review required." if not has_unverified else "Contains offline draft source — human fact-check recommended before publishing", severity="warning")

        script = (proj.get("script_text") or "").strip()
        add_check("content", "Script populated & non-empty", len(script) >= 40, f"Script length: {len(script)} chars")

        scenes = self.db.fetch_all("SELECT * FROM project_scenes WHERE project_id = ?", (project_id,))
        unverified_assets = 0
        for s in scenes:
            if s.get("asset_id"):
                a = self.db.fetch_one("SELECT license_verified FROM assets WHERE id = ?", (s["asset_id"],))
                if not a or not a["license_verified"]:
                    unverified_assets += 1
        add_check("compliance", "All referenced visual assets have verified licenses", unverified_assets == 0, f"{unverified_assets} unverified assets referenced", severity="blocker")

        overall_passed = len(blockers) == 0
        score = round((sum(1 for c in checks if c["passed"]) / max(1, len(checks))) * 100, 1)

        report = {
            "project_id": project_id,
            "checked_at": utc_now_iso(),
            "passed": overall_passed,
            "score_pct": score,
            "blockers": blockers,
            "warnings": warnings,
            "checks": checks,
            "media_probe": probe,
            "video_sha256": sha256_file(video_path) if video_path.is_file() else None,
            "audio_diagnostics": wav_diag,
            "compliance_note": "Automated QA verifies technical integrity and documented asset licenses; it does not constitute legal copyright clearance or guarantee YouTube monetization eligibility.",
        }

        (project_dir / "quality_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        self.db.execute(
            "UPDATE projects SET qa_report_json = ?, status = ?, stage = ?, updated_at = ? WHERE id = ?",
            (
                json.dumps(report, ensure_ascii=False),
                "qa_passed" if overall_passed else "qa_failed",
                "qa_complete",
                utc_now_iso(),
                project_id,
            ),
        )
        return report
