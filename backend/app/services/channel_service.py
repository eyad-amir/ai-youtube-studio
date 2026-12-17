"""Channel integration, analytics aggregation, CSV import, and clearly-labeled sample mode."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.database import Database
from app.providers.youtube import YouTubeProvider


class ChannelService:
    def __init__(self, database: Database):
        self.db = database
        self.youtube = YouTubeProvider(database)

    def list_channels(self) -> list[dict[str, Any]]:
        rows = self.db.fetch_all("SELECT * FROM channels ORDER BY is_demo ASC, last_synced_at DESC")
        for r in rows:
            r["is_demo"] = bool(r["is_demo"])
        return rows

    def get_active_channel(self, channel_id: str | None = None) -> dict[str, Any] | None:
        if channel_id:
            ch = self.db.fetch_one("SELECT * FROM channels WHERE id = ?", (channel_id,))
        else:
            saved_id = self.db.get_setting("active_channel_id")
            ch = self.db.fetch_one("SELECT * FROM channels WHERE id = ?", (saved_id,)) if saved_id else None
            if not ch:
                ch = self.db.fetch_one("SELECT * FROM channels ORDER BY is_demo ASC, last_synced_at DESC LIMIT 1")
        if ch:
            ch["is_demo"] = bool(ch["is_demo"])
        return ch

    def set_active_channel(self, channel_id: str) -> dict[str, Any]:
        ch = self.db.fetch_one("SELECT * FROM channels WHERE id = ?", (channel_id,))
        if not ch:
            raise ValueError(f"Channel not found: {channel_id}")
        self.db.set_setting("active_channel_id", channel_id)
        ch["is_demo"] = bool(ch["is_demo"])
        return ch

    def get_videos(
        self,
        channel_id: str | None = None,
        fmt: str | None = None,
        category: str | None = None,
        days: int | None = None,
    ) -> list[dict[str, Any]]:
        ch = self.get_active_channel(channel_id)
        if not ch:
            return []
        clauses = ["channel_id = ?"]
        params: list[Any] = [ch["id"]]
        if fmt and fmt != "all":
            clauses.append("format = ?")
            params.append(fmt)
        if category and category != "all":
            clauses.append("detected_topic = ?")
            params.append(category)
        if days and days > 0:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            clauses.append("published_at >= ?")
            params.append(cutoff)

        rows = self.db.fetch_all(
            f"SELECT * FROM videos WHERE {' AND '.join(clauses)} ORDER BY published_at DESC",
            tuple(params),
        )
        now = datetime.now(timezone.utc)
        for v in rows:
            v["is_demo"] = bool(v["is_demo"])
            v["tags"] = json.loads(v.get("tags_json") or "[]")
            v["metric_sources"] = json.loads(v.get("metric_sources_json") or "{}")
            # Normalize views by video age
            age_days = 1.0
            try:
                pub = datetime.fromisoformat(str(v.get("published_at", "")).replace("Z", "+00:00"))
                if pub.tzinfo is None:
                    pub = pub.replace(tzinfo=timezone.utc)
                age_days = max(1.0, (now - pub).total_seconds() / 86400.0)
            except Exception:
                age_days = None
            v["age_days"] = round(age_days, 1) if age_days else None
            v["views_per_day"] = round((v.get("views") or 0) / age_days, 2) if age_days else 0.0
            views = max(1, v.get("views") or 0)
            v["engagement_rate_pct"] = round((((v.get("likes") or 0) + (v.get("comments") or 0)) / views) * 100.0, 2)
            v["sub_conversion_per_1k"] = round(((v.get("subscribers_gained") or 0) / views) * 1000.0, 2)
        return rows

    def get_analytics_overview(self, channel_id: str | None = None, days: int | None = None, fmt: str = "all", category: str = "all") -> dict[str, Any]:
        ch = self.get_active_channel(channel_id)
        if not ch:
            return {
                "connected": False,
                "channel": None,
                "is_demo": False,
                "kpis": {},
                "format_comparison": {},
                "category_breakdown": [],
                "videos": [],
                "data_availability": {},
            }
        videos = self.get_videos(ch["id"], fmt=fmt, category=category, days=days)
        total_views = sum(v["views"] for v in videos)
        total_watch_min = round(sum(v["watch_time_minutes"] for v in videos), 1)
        total_subs_gained = sum(v["subscribers_gained"] for v in videos)
        total_likes = sum(v["likes"] for v in videos)
        total_comments = sum(v["comments"] for v in videos)

        ctr_vals = [v["ctr_percent"] for v in videos if v.get("ctr_percent") is not None]
        ret_vals = [v["avg_percentage_viewed"] for v in videos if v.get("avg_percentage_viewed") is not None]
        imp_vals = [v["impressions"] for v in videos if v.get("impressions") is not None]
        avd_vals = [v["avg_view_duration_sec"] for v in videos if (v.get("avg_view_duration_sec") or 0) > 0]

        def group_stats(subset: list[dict[str, Any]]) -> dict[str, Any]:
            if not subset:
                return {"count": 0, "avg_views": 0, "avg_views_per_day": 0, "avg_watch_min": 0, "sub_conversion_per_1k": 0}
            t_v = sum(x["views"] for x in subset)
            t_s = sum(x["subscribers_gained"] for x in subset)
            return {
                "count": len(subset),
                "total_views": t_v,
                "avg_views": round(t_v / len(subset), 1),
                "avg_views_per_day": round(sum(x["views_per_day"] for x in subset) / len(subset), 2),
                "avg_watch_min": round(sum(x["watch_time_minutes"] for x in subset) / len(subset), 1),
                "sub_conversion_per_1k": round((t_s / max(1, t_v)) * 1000.0, 2),
            }

        long_vids = [v for v in videos if v["format"] == "long_form"]
        short_vids = [v for v in videos if v["format"] == "short"]

        cat_map: dict[str, list[dict[str, Any]]] = {}
        for v in videos:
            cat_map.setdefault(v.get("detected_topic") or "Uncategorized", []).append(v)

        cat_breakdown = []
        for cat_name, items in cat_map.items():
            st = group_stats(items)
            st["category"] = cat_name
            st["avg_engagement_pct"] = round(sum(x["engagement_rate_pct"] for x in items) / len(items), 2)
            cat_breakdown.append(st)
        cat_breakdown.sort(key=lambda x: x["avg_views_per_day"], reverse=True)

        return {
            "connected": True,
            "channel": ch,
            "is_demo": ch["is_demo"],
            "data_source": ch["data_source"],
            "kpis": {
                "subscriber_count": ch["subscriber_count"] if ch["data_source"] != "studio_csv" else None,
                "total_channel_views": ch["view_count"],
                "filtered_video_count": len(videos),
                "filtered_views": total_views,
                "watch_time_hours": round(total_watch_min / 60.0, 1) if any(v["is_demo"] or v["metric_sources"].get("watch_time_minutes") in {"studio_csv", "youtube_analytics_api"} for v in videos) else None,
                "subscribers_gained": total_subs_gained if any(v["is_demo"] or v["metric_sources"].get("subscribers_gained") in {"studio_csv", "youtube_analytics_api"} for v in videos) else None,
                "avg_view_duration_sec": round(sum(avd_vals) / len(avd_vals), 1) if avd_vals else None,
                "avg_percentage_viewed": round(sum(ret_vals) / len(ret_vals), 1) if ret_vals else None,
                "avg_ctr_percent": round(sum(ctr_vals) / len(ctr_vals), 2) if ctr_vals else None,
                "total_impressions": sum(imp_vals) if imp_vals else None,
                "engagement_rate_pct": round(((total_likes + total_comments) / max(1, total_views)) * 100.0, 2),
            },
            "format_comparison": {
                "long_form": group_stats(long_vids),
                "short": group_stats(short_vids),
            },
            "category_breakdown": cat_breakdown,
            "videos": videos,
            "data_availability": {
                "views_likes_comments": "available_api_or_csv",
                "watch_time_and_retention": "available" if avd_vals or ret_vals else "requires_analytics_api_or_csv",
                "impressions_and_ctr": "available_from_csv_or_sample" if ctr_vals else "requires_manual_studio_csv_import",
                "revenue": "available" if any(v.get("estimated_revenue") is not None for v in videos) else "requires_monetization_scope_or_csv",
            },
        }

    def load_labeled_demo_channel(self) -> dict[str, Any]:
        """Loads a clearly labeled SAMPLE DEMONSTRATION channel (never confused with real data)."""
        now = datetime.now(timezone.utc)
        ch_id = "DEMO_SAMPLE_CHANNEL_001"
        self.db.execute(
            """
            INSERT INTO channels (
                id, title, handle, description, country, published_at, thumbnail_url, banner_url,
                subscriber_count, view_count, video_count, is_demo, data_source, last_synced_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'demo_sample', ?)
            ON CONFLICT(id) DO UPDATE SET last_synced_at=excluded.last_synced_at, is_demo=1, data_source='demo_sample'
            """,
            (
                ch_id,
                "[SAMPLE DEMO] Tech & Gaming Lab EG",
                "@sample_demo_channel",
                "Clearly labeled sample demonstration dataset for testing AI YouTube Studio before connecting your real Google OAuth channel.",
                "EG",
                (now - timedelta(days=420)).isoformat(),
                "",
                "",
                14850,
                482300,
                14,
                now.isoformat(),
            ),
        )

        sample_videos = [
            ("demo_v01", "RTX 3060 12GB vs RX 6600 XT في 2026 — أفضل كارت شاشة اقتصادي في مصر؟", "GPU & PC Hardware", "long_form", 745, 14, 48200, 2940, 412, 241000, 312, 42.0, 920, 48, 390000, 8.6),
            ("demo_v02", "أقوى تجميعة PC بسعر اقتصادي للألعاب والمونتاج في السوق المصري", "GPU & PC Hardware", "long_form", 680, 28, 36900, 2210, 310, 178500, 290, 42.6, 740, 35, 310000, 7.9),
            ("demo_v03", "القصة الكاملة لشخصية آرثر مورجان | Red Dead Redemption 2 بدون حرق عشوائي", "Gaming Character Stories", "long_form", 1120, 42, 62400, 5180, 690, 485000, 466, 41.6, 1420, 62, 440000, 9.4),
            ("demo_v04", "ليش كروت 8GB VRAM بدأت تعاني في ألعاب 2026؟ تحليل بالأرقام", "GPU & PC Hardware", "long_form", 610, 55, 29800, 1890, 285, 134000, 270, 44.3, 610, 29, 255000, 7.2),
            ("demo_v05", "قصة كريتوس الكاملة من اليونان للنرويج | تحليل نفسي لشخصية God of War", "Gaming Character Stories", "long_form", 1040, 70, 54100, 4320, 540, 392000, 435, 41.8, 1180, 50, 385000, 8.9),
            ("demo_v06", "مقارنة سريعة: RTX 4060 vs RTX 3060 في 60 ثانية #Shorts", "GPU & PC Hardware", "short", 54, 10, 84500, 4100, 195, 59150, 42, 77.8, 310, 45, None, None),
            ("demo_v07", "تفصيلة عبقرية فاتتك في Red Dead Redemption 2 #Shorts", "Gaming Character Stories", "short", 48, 21, 96200, 6350, 240, 64100, 40, 83.3, 410, 38, None, None),
            ("demo_v08", "أخبار التقنية الأسبوعية: تسريبات كروت الشاشة الجديدة وتحديثات الذكاء الاصطناعي", "Tech News", "long_form", 495, 35, 8400, 410, 62, 23500, 168, 33.9, 95, 22, 115000, 4.1),
            ("demo_v09", "فلوج يوم في معرض التقنية بالقاهرة وتجربة أجهزة جديدة", "Vlogs & Misc", "long_form", 560, 63, 3900, 240, 38, 10200, 157, 28.0, 28, 31, 78000, 3.2),
            ("demo_v10", "كيف تختار كارت شاشة مستعمل في مصر بدون ما يتنصب عليك؟ دليل الفحص الكامل", "GPU & PC Hardware", "long_form", 820, 85, 44600, 3420, 510, 272000, 366, 44.6, 1050, 41, 345000, 8.4),
            ("demo_v11", "فتح صندوق ماوس اقتصادي وتجربته في الألعاب التنافسية", "Hardware Unboxing", "long_form", 430, 96, 5200, 290, 44, 12900, 149, 34.6, 42, 18, 92000, 3.8),
            ("demo_v12", "قصة جويل وإيلي في The Last of Us — هل قرار النهاية كان صح؟", "Gaming Character Stories", "long_form", 980, 110, 47800, 3910, 620, 336000, 422, 43.1, 1090, 49, 360000, 8.5),
            ("demo_v13", "3 أخطاء بتدمر أداء جهازك في الألعاب بدون ما تحس #Shorts", "GPU & PC Hardware", "short", 52, 48, 61300, 2890, 150, 40800, 40, 76.9, 230, 29, None, None),
            ("demo_v14", "ملخص أخبار الألعاب والتقنية — أسبوع هادئ نسبياً", "Tech News", "long_form", 460, 125, 6100, 285, 41, 16400, 161, 35.0, 55, 19, 88000, 3.9),
        ]

        for (vid, title, topic, fmt, dur, days_ago, views, likes, comments, wt, avd, pct, sg, sl, imp, ctr) in sample_videos:
            pub = (now - timedelta(days=days_ago)).isoformat()
            sources = {
                "views": "demo_sample",
                "watch_time_minutes": "demo_sample",
                "impressions": "demo_sample" if imp is not None else "unavailable",
                "ctr_percent": "demo_sample" if ctr is not None else "unavailable",
            }
            self.db.execute(
                """
                INSERT INTO videos (
                    id, channel_id, title, description, published_at, duration_seconds, format,
                    detected_topic, tags_json, views, likes, comments, watch_time_minutes,
                    avg_view_duration_sec, avg_percentage_viewed, subscribers_gained, subscribers_lost,
                    impressions, ctr_percent, metric_sources_json, is_demo, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(id) DO UPDATE SET views=excluded.views, updated_at=excluded.updated_at
                """,
                (
                    vid, ch_id, title, f"[SAMPLE DEMO VIDEO] Category: {topic}", pub, dur, fmt,
                    topic, json.dumps([topic, fmt]), views, likes, comments, wt,
                    avd, pct, sg, sl, imp, ctr, json.dumps(sources), now.isoformat(),
                ),
            )

        self.db.set_setting("active_channel_id", ch_id)
        return {"channel_id": ch_id, "videos_loaded": len(sample_videos), "is_demo": True}
