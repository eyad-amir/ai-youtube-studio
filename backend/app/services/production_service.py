"""Full Video Production Pipeline, Extensible Templates, and Structured Project Directory Manager."""

from __future__ import annotations

import json
import re
import uuid
import zipfile
from pathlib import Path
from typing import Any

from app.config import settings
from app.core.events import event_bus
from app.core.hardware import get_hardware_snapshot
from app.core.resource_manager import resource_manager
from app.database import Database, utc_now_iso
from app.providers.llm import LLMProvider, llm_provider
from app.providers.research import build_research_dossier
from app.providers.stt import generate_srt_from_scenes
from app.providers.tts import tts_provider
from app.services.asset_service import AssetService
from app.services.memory_service import MemoryService
from app.services.qa_service import QAService
from app.services.thumbnail_service import ThumbnailService
from app.services.video_renderer import (
    assemble_final_video,
    render_scene_clip,
    render_scene_frame_image,
)

# Extensible Template Registry (additional templates can be registered dynamically without touching core code)
PRODUCTION_TEMPLATES: dict[str, dict[str, Any]] = {
    "gaming_character_story": {
        "name": "Gaming Character Stories",
        "format": "long_form",
        "description": "Cinematic chapter-based character narrative with timeline progression and dramatic pacing.",
        "default_camera": "zoom_in",
        "default_tone": "dramatic",
        "include_chart": False,
        "pacing_wpm": 135,
    },
    "gpu_tech_comparison": {
        "name": "GPU & Technology Comparisons",
        "format": "long_form",
        "description": "Specification cards, animated performance/value charts, pros & cons, and evidence-based verdict.",
        "default_camera": "pan_right",
        "default_tone": "analytical",
        "include_chart": True,
        "pacing_wpm": 145,
    },
    "youtube_shorts": {
        "name": "YouTube Shorts (9:16 Vertical)",
        "format": "short",
        "description": "First-second hook, fast-paced vertical framing (1080x1920), dynamic captions, concise punchline.",
        "default_camera": "zoom_in",
        "default_tone": "energetic",
        "include_chart": False,
        "pacing_wpm": 165,
    },
    "educational_documentary": {
        "name": "Educational & Documentary",
        "format": "long_form",
        "description": "Structured chapters, clear explanations, data graphics, and source-backed narration.",
        "default_camera": "zoom_in",
        "default_tone": "informative",
        "include_chart": True,
        "pacing_wpm": 140,
    },
    "tech_news": {
        "name": "Technology News Briefing",
        "format": "long_form",
        "description": "Timely source-verified headlines, key implications, and concise editorial analysis.",
        "default_camera": "zoom_out",
        "default_tone": "crisp",
        "include_chart": False,
        "pacing_wpm": 155,
    },
    "ranking_comparison": {
        "name": "Ranking & Countdown",
        "format": "long_form",
        "description": "Structured countdown with animated evaluation bars and transparent ranking criteria.",
        "default_camera": "zoom_in",
        "default_tone": "engaging",
        "include_chart": True,
        "pacing_wpm": 150,
    },
}


class ProductionService:
    def __init__(self, database: Database):
        self.db = database
        self.asset_service = AssetService(database)
        self.thumbnail_service = ThumbnailService(database)
        self.qa_service = QAService(database)
        self.memory_service = MemoryService(database)

    def list_templates(self) -> dict[str, Any]:
        custom = self.db.get_setting("custom_templates") or {}
        merged = dict(PRODUCTION_TEMPLATES)
        if isinstance(custom, dict):
            merged.update(custom)
        return merged

    def register_custom_template(
        self, template_id: str, config: dict[str, Any]
    ) -> dict[str, Any]:
        custom = self.db.get_setting("custom_templates") or {}
        custom[template_id] = config
        self.db.set_setting("custom_templates", custom)
        return self.list_templates()

    def get_projects_root(self) -> Path:
        configured = self.db.get_setting("projects_dir")
        p = Path(configured) if configured else settings.projects_dir
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _init_project_dirs(self, project_dir: Path) -> None:
        for sub in (
            "research",
            "assets",
            "audio",
            "scenes",
            "renders",
            "thumbnails",
            "logs",
        ):
            (project_dir / sub).mkdir(parents=True, exist_ok=True)

    def _log(self, project_dir: Path, message: str) -> None:
        log_file = project_dir / "logs" / "production.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(f"[{utc_now_iso()}] {message}\n")

    def create_project(
        self,
        topic: str,
        title: str | None = None,
        category: str = "General",
        template: str = "educational_documentary",
        format_type: str = "long_form",
        language: str = "en",
        channel_id: str | None = None,
        recommendation_id: int | None = None,
        fps: int = 30,
    ) -> dict[str, Any]:
        project_id = f"proj_{uuid.uuid4().hex[:10]}"
        if not channel_id:
            channel_id = self.db.get_setting("active_channel_id")
        resolution = "1080x1920" if format_type == "short" else "1920x1080"
        if format_type == "short":
            template = "youtube_shorts"

        project_dir = self.get_projects_root() / project_id
        self._init_project_dirs(project_dir)
        now = utc_now_iso()
        proj_title = (title or topic).strip()

        self.db.execute(
            """
            INSERT INTO projects (
                id, channel_id, recommendation_id, title, topic, category, template,
                format, language, resolution, fps, status, stage, project_dir, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 'created', ?, ?, ?)
            """,
            (
                project_id,
                channel_id,
                recommendation_id,
                proj_title,
                topic.strip(),
                category,
                template,
                format_type,
                language,
                resolution,
                fps,
                str(project_dir),
                now,
                now,
            ),
        )
        self._log(
            project_dir,
            f"Project created: {proj_title} ({template}, {format_type}, {language})",
        )
        event_bus.emit("project.created", {"project_id": project_id})
        return self.get_project(project_id)

    def list_projects(self) -> list[dict[str, Any]]:
        rows = self.db.fetch_all("SELECT * FROM projects ORDER BY updated_at DESC")
        for r in rows:
            r["seo_metadata"] = json.loads(r.get("seo_metadata_json") or "{}")
            r["qa_report"] = json.loads(r.get("qa_report_json") or "{}")
            r["sources_count"] = len(json.loads(r.get("sources_json") or "[]"))
        return rows

    def get_project(self, project_id: str) -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
        if not row:
            raise ValueError(f"Project not found: {project_id}")
        row["research"] = json.loads(row.get("research_json") or "{}")
        row["sources"] = json.loads(row.get("sources_json") or "[]")
        row["seo_metadata"] = json.loads(row.get("seo_metadata_json") or "{}")
        row["qa_report"] = json.loads(row.get("qa_report_json") or "{}")
        row["synthetic_disclosure"] = bool(row["synthetic_disclosure"])
        scenes = self.db.fetch_all(
            "SELECT * FROM project_scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        )
        for s in scenes:
            s["chart_spec"] = json.loads(s.get("chart_spec_json") or "{}")
        row["scenes"] = scenes
        row["thumbnails"] = self.thumbnail_service.list_project_thumbnails(project_id)
        return row

    def step_research(self, project_id: str, custom_notes: str = "") -> dict[str, Any]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        dossier = build_research_dossier(
            proj["topic"], proj["category"], proj["language"], custom_notes
        )
        (project_dir / "research" / "dossier.json").write_text(
            json.dumps(dossier, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (project_dir / "sources.json").write_text(
            json.dumps(dossier["sources"], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        self.db.execute(
            "UPDATE projects SET research_json = ?, sources_json = ?, stage = 'researched', updated_at = ? WHERE id = ?",
            (
                json.dumps(dossier, ensure_ascii=False),
                json.dumps(dossier["sources"], ensure_ascii=False),
                utc_now_iso(),
                project_id,
            ),
        )
        self._log(
            project_dir,
            f"Research completed: {len(dossier['sources'])} sources, {len(dossier['facts'])} facts.",
        )
        event_bus.emit("project.researched", {"project_id": project_id})
        return dossier

    def step_generate_script(
        self, project_id: str, target_duration_sec: int = 120
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        research = proj.get("research") or {}
        facts = [f.get("claim", "") for f in research.get("facts", [])]

        style_notes = ""
        if proj.get("channel_id"):
            mems = self.memory_service.retrieve_context(
                proj["channel_id"], proj["topic"], limit=4
            )
            style_notes = "; ".join(f"{m['key']}: {m['value']}" for m in mems)

        res = LLMProvider(
            model=self.db.get_setting("ollama_model", settings.ollama_model)
        ).generate_script(
            topic=proj["topic"],
            language=proj["language"],
            template=proj["template"],
            format_type=proj["format"],
            research_facts=facts,
            channel_style=style_notes,
            target_duration_sec=target_duration_sec,
        )
        (project_dir / "script.txt").write_text(res["script"], encoding="utf-8")
        self.db.execute(
            "UPDATE projects SET script_text = ?, stage = 'scripted', updated_at = ? WHERE id = ?",
            (res["script"], utc_now_iso(), project_id),
        )
        self._log(
            project_dir,
            f"Script generated via {res['provider']} ({len(res['script'])} chars).",
        )
        event_bus.emit("project.scripted", {"project_id": project_id})
        return res

    def update_script(self, project_id: str, script_text: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        (project_dir / "script.txt").write_text(script_text, encoding="utf-8")
        self.db.execute(
            "UPDATE projects SET script_text = ?, version = version + 1, updated_at = ? WHERE id = ?",
            (script_text, utc_now_iso(), project_id),
        )
        return self.get_project(project_id)

    def step_plan_scenes(self, project_id: str) -> list[dict[str, Any]]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        script = (proj.get("script_text") or "").strip()
        if not script:
            self.step_generate_script(project_id)
            proj = self.get_project(project_id)
            script = proj["script_text"]

        templates = self.list_templates()
        tmpl_cfg = templates.get(
            proj["template"], PRODUCTION_TEMPLATES["educational_documentary"]
        )

        # Split script by [SECTION] headings or paragraphs
        blocks = re.split(r"\n\s*\n+", script)
        parsed_scenes: list[dict[str, Any]] = []
        cameras = ["zoom_in", "pan_right", "zoom_out", "zoom_in"]

        for idx, blk in enumerate(blocks):
            blk = blk.strip()
            if not blk:
                continue
            m = re.match(r"^\[([^\]\n]+)\]\s*(.*)$", blk, flags=re.DOTALL)
            if m:
                heading = m.group(1).strip().title()
                narration = m.group(2).strip() or heading
            else:
                heading = f"Scene {idx + 1}"
                narration = blk

            words = max(4, len(narration.split()))
            est_dur = round(
                max(
                    3.0,
                    min(
                        14.0,
                        (words / max(100, tmpl_cfg.get("pacing_wpm", 145))) * 60.0
                        + 1.0,
                    ),
                ),
                1,
            )

            # Only show charts when the editor supplied actual data.
            matched = self.asset_service.match_asset_for_scene(
                f"{heading} {narration}", proj["category"]
            )
            visual_type = "motion_card"
            chart_spec: dict[str, Any] = {}
            asset_id = None

            if matched:
                visual_type = "asset"
                asset_id = matched["id"]
            parsed_scenes.append(
                {
                    "scene_index": len(parsed_scenes),
                    "heading": heading,
                    "narration": narration,
                    "duration_sec": est_dur,
                    "visual_type": visual_type,
                    "visual_prompt": f"{proj['category']} visual illustrating: {heading}",
                    "asset_id": asset_id,
                    "chart_spec": chart_spec,
                    "on_screen_text": narration[:160],
                    "camera_motion": cameras[idx % len(cameras)],
                    "transition": "fade",
                    "emotional_tone": tmpl_cfg.get("default_tone", "informative"),
                    "sfx": "whoosh_soft" if idx == 0 else "",
                }
            )

        self.db.execute(
            "DELETE FROM project_scenes WHERE project_id = ?", (project_id,)
        )
        now = utc_now_iso()
        for sc in parsed_scenes:
            self.db.execute(
                """
                INSERT INTO project_scenes (
                    project_id, scene_index, heading, narration, duration_sec, visual_type,
                    visual_prompt, asset_id, chart_spec_json, on_screen_text, camera_motion,
                    transition, emotional_tone, sfx, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    sc["scene_index"],
                    sc["heading"],
                    sc["narration"],
                    sc["duration_sec"],
                    sc["visual_type"],
                    sc["visual_prompt"],
                    sc["asset_id"],
                    json.dumps(sc["chart_spec"], ensure_ascii=False),
                    sc["on_screen_text"],
                    sc["camera_motion"],
                    sc["transition"],
                    sc["emotional_tone"],
                    sc["sfx"],
                    now,
                ),
            )

        (project_dir / "scene_plan.json").write_text(
            json.dumps(parsed_scenes, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.db.execute(
            "UPDATE projects SET stage = 'planned', updated_at = ? WHERE id = ?",
            (now, project_id),
        )
        self._log(project_dir, f"Scene plan created with {len(parsed_scenes)} scenes.")
        return self.get_project(project_id)["scenes"]

    def update_scene(
        self, project_id: str, scene_id: int, updates: dict[str, Any]
    ) -> dict[str, Any]:
        scene = self.db.fetch_one(
            "SELECT * FROM project_scenes WHERE id = ? AND project_id = ?",
            (scene_id, project_id),
        )
        if not scene:
            raise ValueError("Scene not found.")
        allowed = {
            "heading",
            "narration",
            "duration_sec",
            "visual_type",
            "visual_prompt",
            "asset_id",
            "on_screen_text",
            "camera_motion",
            "transition",
            "emotional_tone",
            "sfx",
        }
        sets = []
        params: list[Any] = []
        for k, v in updates.items():
            if k in allowed:
                sets.append(f"{k} = ?")
                params.append(v)
        if "chart_spec" in updates:
            sets.append("chart_spec_json = ?")
            params.append(json.dumps(updates["chart_spec"], ensure_ascii=False))
        if sets:
            sets.append("updated_at = ?")
            params.append(utc_now_iso())
            params.append(scene_id)
            self.db.execute(
                "UPDATE projects SET stage = 'edited', qa_report_json = '{}', updated_at = ? WHERE id = ?",
                (utc_now_iso(), project_id),
            )
            self.db.execute(
                f"UPDATE project_scenes SET {', '.join(sets)} WHERE id = ?",
                tuple(params),
            )
        updated = self.db.fetch_one(
            "SELECT * FROM project_scenes WHERE id = ?", (scene_id,)
        )
        assert updated is not None
        updated["chart_spec"] = json.loads(updated.get("chart_spec_json") or "{}")
        return updated

    def step_generate_voice(
        self,
        project_id: str,
        provider: str = "auto",
        voice_name: str = "",
        speed: float = 1.0,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        scenes = proj["scenes"]
        if not scenes:
            scenes = self.step_plan_scenes(project_id)

        full_narration = " . ".join(
            s["narration"] for s in scenes if s.get("narration")
        )
        pron_dict = self.db.get_setting("pronunciation_dictionary") or {}
        out_wav = project_dir / "audio" / "voiceover.wav"
        res = tts_provider.synthesize(
            text=full_narration,
            output_wav=out_wav,
            language=proj["language"],
            provider=provider,
            voice_name=voice_name,
            speed=speed,
            pronunciation_dict=pron_dict,
            normalize=True,
        )

        return self.attach_narration(project_id, out_wav, res)

    def attach_narration(
        self, project_id: str, out_wav: Path, res: dict[str, Any]
    ) -> dict[str, Any]:
        project = self.get_project(project_id)
        project_dir = Path(project["project_dir"])
        scenes = project["scenes"] or self.step_plan_scenes(project_id)
        # Scene duration is estimated from text length. This is not word alignment.
        audio_dur = float(res["diagnostics"].get("duration_sec", 0.0))
        if audio_dur >= 2.0 and scenes:
            total_chars = sum(max(10, len(s.get("narration", ""))) for s in scenes)
            for s in scenes:
                share = max(
                    2.0,
                    round(
                        audio_dur
                        * (max(10, len(s.get("narration", ""))) / total_chars),
                        2,
                    ),
                )
                self.db.execute(
                    "UPDATE project_scenes SET duration_sec = ? WHERE id = ?",
                    (share, s["id"]),
                )

        # Regenerate synchronized SRT subtitles
        updated_scenes = self.get_project(project_id)["scenes"]
        srt_path = project_dir / "subtitles.srt"
        srt_info = generate_srt_from_scenes(updated_scenes, srt_path)

        synthetic_flag = 1 if res["provider_used"] != "manual_audio" else 0
        self.db.execute(
            """
            UPDATE projects
            SET voice_provider = ?, voice_name = ?, audio_path = ?, subtitle_path = ?,
                synthetic_disclosure = ?, stage = 'voiced', updated_at = ?
            WHERE id = ?
            """,
            (
                res["provider_used"],
                res["voice_used"],
                str(out_wav),
                str(srt_path),
                synthetic_flag,
                utc_now_iso(),
                project_id,
            ),
        )
        self._log(
            project_dir,
            f"Voiceover generated via {res['provider_used']} ({audio_dur:.1f}s) + {srt_info['cue_count']} SRT cues.",
        )
        res["subtitles"] = srt_info
        return res

    def render_single_scene(self, project_id: str, scene_id: int) -> dict[str, Any]:
        """Re-renders a single scene clip independently for fast iterative editing."""
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        scenes = proj["scenes"]
        scene = next((s for s in scenes if s["id"] == scene_id), None)
        if not scene:
            raise ValueError("Scene not found.")

        hw = get_hardware_snapshot(self.db.get_setting("performance_profile"))
        prof = hw["profile_config"]
        w, h = [int(x) for x in str(proj["resolution"]).split("x")]

        asset_path = None
        if scene.get("asset_id"):
            a = self.db.fetch_one(
                "SELECT file_path FROM assets WHERE id = ?", (scene["asset_id"],)
            )
            if not a or not Path(a["file_path"]).is_file():
                raise ValueError("Referenced asset is missing")
            if a and Path(a["file_path"]).exists():
                asset_path = Path(a["file_path"])

        ch_name = "AI YouTube Studio"
        if proj.get("channel_id"):
            ch = self.db.fetch_one(
                "SELECT title FROM channels WHERE id = ?", (proj["channel_id"],)
            )
            if ch:
                ch_name = ch["title"]

        frame_png = project_dir / "scenes" / f"scene_{scene['scene_index']:02d}.png"
        render_scene_frame_image(
            scene=scene,
            out_png=frame_png,
            width=w,
            height=h,
            template=proj["template"],
            scene_index=scene["scene_index"],
            total_scenes=len(scenes),
            channel_name=ch_name,
            asset_path=asset_path,
        )
        clip_mp4 = project_dir / "renders" / f"scene_{scene['scene_index']:02d}.mp4"
        with resource_manager.acquire_heavy_slot("ffmpeg:scene"):
            res = render_scene_clip(
                image_path=frame_png,
                out_mp4=clip_mp4,
                duration_sec=float(scene["duration_sec"]),
                width=w,
                height=h,
                fps=int(proj["fps"]),
                camera_motion=scene.get("camera_motion", "zoom_in"),
                encoder=hw["ffmpeg"]["preferred_encoder"],
                preset=prof["ffmpeg_preset"],
                crf=int(prof["ffmpeg_crf"]),
                threads=max(
                    1,
                    min(
                        int(prof["max_cpu_threads"]),
                        int(
                            self.db.get_setting(
                                "max_cpu_threads", settings.max_cpu_threads
                            )
                        ),
                    ),
                ),
                enable_ken_burns=bool(prof["enable_ken_burns"]),
            )
        self.db.execute(
            "UPDATE project_scenes SET rendered_clip_path = ?, updated_at = ? WHERE id = ?",
            (str(clip_mp4), utc_now_iso(), scene_id),
        )
        return res

    def step_render_video(
        self, project_id: str, bg_music_asset_id: str | None = None
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        resource_manager.check_disk_space(
            project_dir,
            max(
                0.5,
                float(
                    self.db.get_setting("min_free_disk_gb", settings.min_free_disk_gb)
                ),
            ),
        )

        if not proj["scenes"]:
            self.step_plan_scenes(project_id)
            proj = self.get_project(project_id)
        if not proj.get("audio_path") or not Path(proj["audio_path"]).exists():
            self.step_generate_voice(project_id)
            proj = self.get_project(project_id)

        clip_paths: list[Path] = []
        encoders_used: set[str] = set()
        for sc in proj["scenes"]:
            r = self.render_single_scene(project_id, sc["id"])
            clip_paths.append(Path(r["clip_path"]))
            encoders_used.add(r["encoder_used"])

        bg_music_path = None
        if bg_music_asset_id:
            a = self.db.fetch_one(
                "SELECT file_path FROM assets WHERE id = ? AND asset_type = 'music' AND license_verified = 1",
                (bg_music_asset_id,),
            )
            if not a or not Path(a["file_path"]).is_file():
                raise ValueError("Referenced asset is missing")
            if a and Path(a["file_path"]).exists():
                bg_music_path = Path(a["file_path"])

        timeline = {
            "project_id": project_id,
            "resolution": proj["resolution"],
            "fps": proj["fps"],
            "scenes": [
                {
                    "index": s["scene_index"],
                    "heading": s["heading"],
                    "duration_sec": s["duration_sec"],
                    "clip": str(clip_paths[i]),
                }
                for i, s in enumerate(proj["scenes"])
            ],
            "audio_path": proj["audio_path"],
            "subtitle_path": proj["subtitle_path"],
        }
        (project_dir / "timeline.json").write_text(
            json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        final_mp4 = project_dir / "final_video.mp4"
        mux = assemble_final_video(
            clip_paths=clip_paths,
            voice_audio_path=Path(proj["audio_path"]),
            out_mp4=final_mp4,
            subtitle_srt=Path(proj["subtitle_path"])
            if proj.get("subtitle_path")
            else None,
            bg_music_path=bg_music_path,
        )

        # Generate SEO metadata & default thumbnails
        seo = llm_provider.generate_seo_metadata(
            topic=proj["topic"],
            script=proj["script_text"],
            language=proj["language"],
            category=proj["category"],
            sources=proj["sources"],
            scenes=proj["scenes"],
        )
        (project_dir / "metadata.json").write_text(
            json.dumps(seo, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        self.db.execute(
            """
            UPDATE projects
            SET output_video_path = ?, seo_metadata_json = ?, status = 'rendered', stage = 'rendered', updated_at = ?
            WHERE id = ?
            """,
            (
                str(final_mp4),
                json.dumps(seo, ensure_ascii=False),
                utc_now_iso(),
                project_id,
            ),
        )
        self._log(
            project_dir,
            f"Final MP4 rendered: {final_mp4.name} ({mux['file_size_mb']} MB, encoders={sorted(encoders_used)}).",
        )

        if not proj["thumbnails"]:
            self.thumbnail_service.generate_variants_for_project(
                project_id, styles=["cinematic", "character_focus", "minimalist"] if proj["template"] == "gaming_character_story" else ["curiosity", "comparison", "data_focused"]
            )

        qa = self.qa_service.run_qa(project_id)
        event_bus.emit(
            "project.rendered", {"project_id": project_id, "qa_passed": qa["passed"]}
        )
        return {
            "project_id": project_id,
            "output_video_path": str(final_mp4),
            "file_size_mb": mux["file_size_mb"],
            "encoders_used": sorted(encoders_used),
            "seo_metadata": seo,
            "qa_report": qa,
        }

    def run_full_pipeline(
        self, project_id: str, custom_notes: str = "", voice_provider: str = "auto"
    ) -> dict[str, Any]:
        """Executes end-to-end production from topic -> playable QA-verified MP4 + thumbnails + SEO."""
        self.step_research(project_id, custom_notes=custom_notes)
        self.step_generate_script(project_id)
        self.step_plan_scenes(project_id)
        self.step_generate_voice(project_id, provider=voice_provider)
        return self.step_render_video(project_id)

    def export_project_zip(self, project_id: str) -> Path:
        proj = self.get_project(project_id)
        project_dir = Path(proj["project_dir"])
        zip_path = settings.data_dir / "backups" / f"{project_id}_export.zip"
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in project_dir.rglob("*"):
                if p.is_file() and p.resolve().is_relative_to(project_dir.resolve()):
                    zf.write(p, p.relative_to(project_dir))
        return zip_path
