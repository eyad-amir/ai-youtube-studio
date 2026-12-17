"""Persistent Channel Memory & Personalization Store (CRUD + TF-IDF retrieval)."""
from __future__ import annotations

import json
from typing import Any

from app.database import Database, utc_now_iso


class MemoryService:
    def __init__(self, database: Database):
        self.db = database

    def list_memories(self, channel_id: str, memory_type: str | None = None) -> list[dict[str, Any]]:
        if memory_type:
            rows = self.db.fetch_all(
                "SELECT * FROM channel_memory WHERE channel_id = ? AND memory_type = ? ORDER BY updated_at DESC",
                (channel_id, memory_type),
            )
        else:
            rows = self.db.fetch_all(
                "SELECT * FROM channel_memory WHERE channel_id = ? ORDER BY memory_type, updated_at DESC",
                (channel_id,),
            )
        for r in rows:
            try:
                r["value"] = json.loads(r["value_json"])
            except Exception:
                r["value"] = r["value_json"]
        return rows

    def upsert_memory(self, channel_id: str, memory_type: str, key: str, value: Any, notes: str = "") -> dict[str, Any]:
        now = utc_now_iso()
        val_json = json.dumps(value, ensure_ascii=False)
        self.db.execute(
            """
            INSERT INTO channel_memory (channel_id, memory_type, key, value_json, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(channel_id, memory_type, key) DO UPDATE SET
                value_json = excluded.value_json,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (channel_id, memory_type, key, val_json, notes, now),
        )
        row = self.db.fetch_one(
            "SELECT * FROM channel_memory WHERE channel_id = ? AND memory_type = ? AND key = ?",
            (channel_id, memory_type, key),
        )
        assert row is not None
        row["value"] = value
        return row

    def delete_memory(self, memory_id: int) -> bool:
        self.db.execute("DELETE FROM channel_memory WHERE id = ?", (memory_id,))
        return True

    def initialize_from_channel(self, channel_id: str, channel_title: str, top_categories: list[str]) -> None:
        defaults = [
            ("identity", "channel_name", channel_title, "Synced from connected channel"),
            ("identity", "preferred_language", "ar-EG", "Default narration/UI preference (editable)"),
            ("strategy", "core_categories", top_categories[:3], "Discovered from historical channel videos"),
            ("creative", "writing_style", "Evidence-backed, authentic, zero clickbait, conversational pacing", "Editable creative guideline"),
            ("creative", "editing_style", "Clean 1080p motion graphics, dynamic charts, synchronized subtitles", "Editable editing guideline"),
            ("creative", "thumbnail_preferences", {"high_contrast": True, "max_words": 5, "arabic_rtl": True}, "Editable thumbnail guideline"),
        ]
        for mtype, k, val, note in defaults:
            existing = self.db.fetch_one(
                "SELECT id FROM channel_memory WHERE channel_id = ? AND memory_type = ? AND key = ?",
                (channel_id, mtype, k),
            )
            if not existing:
                self.upsert_memory(channel_id, mtype, k, val, note)

    def retrieve_context(self, channel_id: str, query: str = "", limit: int = 8) -> list[dict[str, Any]]:
        """Retrieves relevant channel memory entries for script & strategy personalization."""
        memories = self.list_memories(channel_id)
        if not memories:
            return []
        if not query.strip():
            return memories[:limit]

        q_tokens = set(query.lower().split())
        scored: list[tuple[int, dict[str, Any]]] = []
        for m in memories:
            blob = f"{m['memory_type']} {m['key']} {m['value_json']} {m['notes']}".lower()
            overlap = sum(1 for t in q_tokens if t in blob)
            priority = 2 if m["memory_type"] in ("identity", "creative") else 0
            scored.append((overlap + priority, m))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [m for _, m in scored[:limit]]

    def record_recommendation_decision(self, channel_id: str, title: str, category: str, decision: str, feedback: str = "") -> None:
        key = f"{decision}_{abs(hash(title)) % 100000}"
        self.upsert_memory(
            channel_id,
            memory_type="decision_history",
            key=key,
            value={"title": title, "category": category, "decision": decision, "feedback": feedback},
            notes=f"User {decision} recommendation",
        )
