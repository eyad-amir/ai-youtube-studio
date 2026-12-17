"""Continuous Performance Learning Engine (24h/7d/30d tracking, statistical confidence & lessons)."""
from __future__ import annotations

import statistics
from typing import Any

from app.database import Database, utc_now_iso
from app.services.channel_service import ChannelService
from app.services.memory_service import MemoryService


class LearningService:
    def __init__(self, database: Database):
        self.db = database
        self.channel_service = ChannelService(database)
        self.memory_service = MemoryService(database)

    def evaluate_video_performance(self, video_id: str, interval_label: str = "7d", channel_id: str | None = None) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")
        videos = self.channel_service.get_videos(ch["id"])
        target = next((v for v in videos if v["id"] == video_id), None)
        if not target:
            raise ValueError(f"Video not found: {video_id}")

        # Compare against peer videos of same format & category (or same format fallback)
        peers = [v for v in videos if v["id"] != video_id and v["format"] == target["format"] and v["detected_topic"] == target["detected_topic"]]
        if len(peers) < 2:
            peers = [v for v in videos if v["id"] != video_id and v["format"] == target["format"]]

        sample_size = len(peers)
        baseline_views = statistics.median([p["views"] for p in peers]) if peers else max(1, target["views"])
        baseline_vpd = statistics.median([p["views_per_day"] for p in peers]) if peers else max(0.1, target["views_per_day"])
        ratio = round(target["views_per_day"] / max(0.1, baseline_vpd), 2)
        confidence = "high" if sample_size >= 5 else ("medium" if sample_size >= 3 else "low")

        now = utc_now_iso()
        snap_id = self.db.execute(
            """
            INSERT INTO performance_snapshots (
                channel_id, video_id, interval_label, views, watch_time_minutes,
                avg_view_duration_sec, ctr_percent, subscribers_gained, likes, comments,
                baseline_views, performance_ratio, captured_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ch["id"], video_id, interval_label, target["views"], target["watch_time_minutes"],
                target["avg_view_duration_sec"], target.get("ctr_percent"), target["subscribers_gained"],
                target["likes"], target["comments"], baseline_views, ratio, now,
            ),
        )

        # Generate cautious statistical lesson (avoid correlation=causation or weak auto-edits)
        if ratio >= 1.35:
            obs = f"'{target['title'][:55]}' outperformed similar {target['format']} peers by {ratio}x ({target['views_per_day']}/day vs baseline {baseline_vpd:.1f}/day)."
            lesson = f"Topic angle in '{target['detected_topic']}' resonated strongly with viewers (observed across n={sample_size} peers)."
            action = "Plan a sequel or companion Short while preserving this hook & pacing structure."
        elif ratio <= 0.65:
            obs = f"'{target['title'][:55]}' trailed similar {target['format']} peers at {ratio}x baseline velocity."
            if target.get("ctr_percent") is not None and target["ctr_percent"] < 5.0:
                lesson = f"Low observed CTR ({target['ctr_percent']}%) correlates with lower reach; packaging (title/thumbnail) is the first hypothesis to test."
                action = "Manually review and A/B test a clearer title/thumbnail (do not auto-edit without sufficient sample)."
            else:
                lesson = "Lower velocity may reflect topic demand or packaging; verify Impressions/CTR via Studio CSV before modifying metadata."
                action = "Import Studio CSV CTR data and avoid repeating this exact angle unless redesigned."
        else:
            obs = f"'{target['title'][:55]}' performed near channel baseline ({ratio}x)."
            lesson = "Solid baseline consistency — monitor 30-day evergreen tail and subscriber conversion."
            action = "Keep in standard rotation; consider extracting a vertical Short from its highest-value segment."

        lesson_id = self.db.execute(
            """
            INSERT INTO learning_lessons (
                channel_id, video_id, category, observation, lesson, recommended_action,
                sample_size, confidence, applied_to_strategy, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (ch["id"], video_id, target["detected_topic"], obs, lesson, action, sample_size, confidence, now),
        )
        return {
            "snapshot_id": snap_id,
            "lesson_id": lesson_id,
            "video_id": video_id,
            "interval_label": interval_label,
            "performance_ratio": ratio,
            "baseline_views": baseline_views,
            "sample_size": sample_size,
            "confidence": confidence,
            "observation": obs,
            "lesson": lesson,
            "recommended_action": action,
            "auto_metadata_change_blocked": True,
        }

    def run_cycle(self, channel_id: str | None = None) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")
        videos = self.channel_service.get_videos(ch["id"])[:6]
        evaluated = []
        for v in videos:
            if v["age_days"] is None:
                continue
            interval = f"observed at {v['age_days']}d"
            evaluated.append(self.evaluate_video_performance(v["id"], interval_label=interval, channel_id=ch["id"]))

        # Store top learning summary in Channel Memory
        if evaluated:
            top = max(evaluated, key=lambda x: x["performance_ratio"])
            self.memory_service.upsert_memory(
                ch["id"],
                memory_type="learning_summary",
                key="latest_cycle",
                value={"evaluated_count": len(evaluated), "top_ratio": top["performance_ratio"], "top_lesson": top["lesson"]},
                notes="Updated by Continuous Performance Learning cycle",
            )
        return {"evaluated_count": len(evaluated), "results": evaluated}

    def get_learning_dashboard(self, channel_id: str | None = None) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return {"snapshots": [], "lessons": [], "follow_up_opportunities": []}
        snapshots = self.db.fetch_all(
            "SELECT * FROM performance_snapshots WHERE channel_id = ? ORDER BY id DESC LIMIT 30",
            (ch["id"],),
        )
        lessons = self.db.fetch_all(
            "SELECT * FROM learning_lessons WHERE channel_id = ? ORDER BY id DESC LIMIT 30",
            (ch["id"],),
        )
        follow_ups = [s for s in snapshots if float(s.get("performance_ratio", 0)) >= 1.25][:5]
        return {
            "snapshots": snapshots,
            "lessons": lessons,
            "follow_up_opportunities": follow_ups,
            "guardrail_note": "Statistical confidence reflects peer sample size. Published YouTube titles/thumbnails are never modified automatically on weak evidence.",
        }
