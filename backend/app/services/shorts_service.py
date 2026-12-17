"""Automatic Shorts Generation (standalone vertical Shorts & intelligent long-form extraction)."""
from __future__ import annotations

import json
from typing import Any

from app.database import Database, utc_now_iso
from app.services.production_service import ProductionService


class ShortsService:
    def __init__(self, database: Database):
        self.db = database
        self.production = ProductionService(database)

    def extract_short_from_project(self, source_project_id: str, render_now: bool = False) -> dict[str, Any]:
        """Identifies the strongest narrative hook & key insight from a long-form project and builds a standalone 9:16 Short."""
        src = self.production.get_project(source_project_id)
        scenes = src.get("scenes") or []
        if not scenes:
            raise ValueError("Source project has no planned scenes to extract a Short from.")

        # Select opening hook + highest-information middle scene + tight punchline (never a random raw crop)
        hook_scene = scenes[0]
        core_scenes = sorted(
            scenes[1:-1] if len(scenes) > 2 else scenes[1:],
            key=lambda s: (1 if s.get("visual_type") == "chart" else 0, len(s.get("narration", ""))),
            reverse=True,
        )[:2]
        outro_line = (
            "اشترك في القناة عشان تشوف التحليل الكامل بالمصادر."
            if str(src["language"]).startswith("ar")
            else "Watch the full evidence-backed breakdown on the channel and subscribe for more."
        )

        short_script_parts = [
            f"[HOOK]\n{hook_scene['narration'][:220]}",
            *[f"[KEY POINT {i+1}]\n{sc['narration'][:240]}" for i, sc in enumerate(core_scenes)],
            f"[PUNCHLINE]\n{outro_line}",
        ]
        short_script = "\n\n".join(short_script_parts)

        short_proj = self.production.create_project(
            topic=src["topic"],
            title=f"{src['title'][:62]} #Shorts",
            category=src["category"],
            template="youtube_shorts",
            format_type="short",
            language=src["language"],
            channel_id=src.get("channel_id"),
        )
        # Preserve source manifest for fact integrity
        self.db.execute(
            "UPDATE projects SET sources_json = ?, research_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(src["sources"], ensure_ascii=False), json.dumps(src["research"], ensure_ascii=False), utc_now_iso(), short_proj["id"]),
        )
        self.production.update_script(short_proj["id"], short_script)
        self.production.step_plan_scenes(short_proj["id"])

        result: dict[str, Any] = {
            "short_project_id": short_proj["id"],
            "source_project_id": source_project_id,
            "format": "short",
            "resolution": "1080x1920",
            "approval_required": True,
        }
        if render_now:
            self.production.step_generate_voice(short_proj["id"], provider="windows_sapi" if src.get("voice_provider") == "windows_sapi" else "auto")
            result["render"] = self.production.step_render_video(short_proj["id"])
        return result
