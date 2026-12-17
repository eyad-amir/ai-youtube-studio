"""Autonomous Content Calendar (Daily/Weekly/Monthly planning & dynamic rebalancing)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.database import Database, utc_now_iso
from app.services.channel_service import ChannelService
from app.services.strategy_service import StrategyService


class CalendarService:
    def __init__(self, database: Database):
        self.db = database
        self.channel_service = ChannelService(database)
        self.strategy_service = StrategyService(database)

    def list_entries(self, channel_id: str | None = None) -> list[dict[str, Any]]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return []
        return self.db.fetch_all(
            "SELECT * FROM calendar_entries WHERE channel_id = ? ORDER BY scheduled_date ASC, id ASC",
            (ch["id"],),
        )

    def generate_calendar(
        self,
        horizon_days: int = 30,
        goal: str = "subscriber_growth",
        long_form_per_week: int = 1,
        shorts_per_week: int = 2,
        channel_id: str | None = None,
    ) -> list[dict[str, Any]]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")

        recs = self.strategy_service.list_recommendations(ch["id"])
        if not recs:
            recs = self.strategy_service.generate_recommendations(ch["id"], count=8)

        # Filter out Reconsider/rejected ideas
        viable = [r for r in recs if r.get("status") != "rejected" and r.get("priority_tier") != "Reconsider"]
        long_recs = [r for r in viable if r["recommended_format"] == "long_form"]
        short_recs = [r for r in viable if r["recommended_format"] == "short"]

        # Clear unstarted planned entries to rebuild cleanly
        self.db.execute("DELETE FROM calendar_entries WHERE channel_id = ? AND status = 'planned'", (ch["id"],))
        start = date.today() + timedelta(days=1)
        now = utc_now_iso()
        weeks = max(1, (horizon_days + 6) // 7)

        li = 0
        si = 0
        for wk in range(weeks):
            wk_start = start + timedelta(days=wk * 7)
            # Schedule long-form uploads
            for slot in range(max(1, long_form_per_week)):
                day_offset = min(6, 1 + slot * 3)
                sched = wk_start + timedelta(days=day_offset)
                if (sched - start).days >= horizon_days:
                    continue
                if long_recs:
                    r = long_recs[li % len(long_recs)]
                    li += 1
                    title = r["title"] if li <= len(long_recs) else f"{r['category']} Series Ep.{wk + 1}: {r['title'][:45]}"
                    rec_id = r["id"]
                    cat = r["category"]
                else:
                    title = f"Weekly Core Deep Dive (Week {wk + 1})"
                    rec_id = None
                    cat = "Core Niche"

                self.db.execute(
                    """
                    INSERT INTO calendar_entries (
                        channel_id, recommendation_id, title, category, format,
                        scheduled_date, goal, series_name, status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'long_form', ?, ?, ?, 'planned', ?, ?, ?)
                    """,
                    (ch["id"], rec_id, title, cat, sched.isoformat(), goal, f"{cat} Series", f"Auto-planned for goal: {goal}", now, now),
                )

            # Schedule Shorts
            for slot in range(max(0, shorts_per_week)):
                day_offset = min(6, 2 + slot * 2)
                sched = wk_start + timedelta(days=day_offset)
                if (sched - start).days >= horizon_days:
                    continue
                if short_recs:
                    r = short_recs[si % len(short_recs)]
                    si += 1
                    title = r["title"] if si <= len(short_recs) else f"Quick Highlight #{si}: {r['category']} #Shorts"
                    rec_id = r["id"]
                    cat = r["category"]
                else:
                    title = f"Highlight Short #{wk + 1}-{slot + 1} #Shorts"
                    rec_id = None
                    cat = "Highlights"

                self.db.execute(
                    """
                    INSERT INTO calendar_entries (
                        channel_id, recommendation_id, title, category, format,
                        scheduled_date, goal, series_name, status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'short', ?, ?, ?, 'planned', ?, ?, ?)
                    """,
                    (ch["id"], rec_id, title, cat, sched.isoformat(), goal, f"{cat} Shorts", f"Auto-planned Short for goal: {goal}", now, now),
                )

        return self.list_entries(ch["id"])

    def update_entry(self, entry_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        allowed = {"title", "category", "format", "scheduled_date", "goal", "series_name", "status", "notes", "project_id"}
        sets = []
        params: list[Any] = []
        for k, v in updates.items():
            if k in allowed:
                sets.append(f"{k} = ?")
                params.append(v)
        if sets:
            sets.append("updated_at = ?")
            params.append(utc_now_iso())
            params.append(entry_id)
            self.db.execute(f"UPDATE calendar_entries SET {', '.join(sets)} WHERE id = ?", tuple(params))
        row = self.db.fetch_one("SELECT * FROM calendar_entries WHERE id = ?", (entry_id,))
        if not row:
            raise ValueError("Calendar entry not found.")
        return row

    def delete_entry(self, entry_id: int) -> bool:
        self.db.execute("DELETE FROM calendar_entries WHERE id = ?", (entry_id,))
        return True
