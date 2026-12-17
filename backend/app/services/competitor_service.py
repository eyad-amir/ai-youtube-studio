"""Competitor Intelligence & Public Trend Discovery (Strictly Public Data Only)."""
from __future__ import annotations

import json
import re
import uuid
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.core.security import sanitize_untrusted_text
from app.database import Database, utc_now_iso
from app.services.channel_service import ChannelService


def _classify_title_pattern(title: str) -> str:
    t = title.lower()
    if "vs" in t or "مقارنة" in t:
        return "Head-to-Head Comparison"
    if re.search(r"\b(top|best|\d+)\b", t) or "أفضل" in t:
        return "List / Ranking"
    if "?" in title or "؟" in title or any(w in t for w in ("why", "how", "ليش", "كيف", "لماذا")):
        return "Curiosity / Question"
    if any(w in t for w in ("story", "lore", "قصة", "شخصية")):
        return "Story / Documentary"
    return "Direct Topic Statement"


class CompetitorService:
    def __init__(self, database: Database):
        self.db = database
        self.channel_service = ChannelService(database)

    def add_competitor(
        self,
        name: str,
        handle: str = "",
        url: str = "",
        subscriber_count: int = 0,
        upload_freq_per_week: float = 0.0,
        topics: list[str] | None = None,
        notes: str = "",
        channel_id: str | None = None,
        sample_videos: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel connected.")
        comp_id = f"comp_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()

        vids = sample_videos or []
        avg_views = round(sum(int(v.get("views", 0)) for v in vids) / max(1, len(vids)), 1) if vids else 0.0

        self.db.execute(
            """
            INSERT INTO competitors (
                id, channel_id, name, handle, url, subscriber_count, avg_views,
                upload_freq_per_week, topics_json, notes, data_source, last_analyzed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'public_manual_or_feed', ?)
            """,
            (
                comp_id, ch["id"], name.strip(), handle.strip(), url.strip(),
                int(subscriber_count), avg_views, float(upload_freq_per_week),
                json.dumps(topics or [], ensure_ascii=False), sanitize_untrusted_text(notes, 1000), now,
            ),
        )

        for v in vids:
            vid = v.get("id") or f"cv_{uuid.uuid4().hex[:10]}"
            title = sanitize_untrusted_text(str(v.get("title", "Untitled")), 200)
            self.db.execute(
                """
                INSERT INTO competitor_videos (
                    id, competitor_id, title, published_at, duration_seconds, views,
                    likes, comments, topic, title_pattern, thumbnail_style, url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid, comp_id, title, v.get("published_at", now), int(v.get("duration_seconds", 600)),
                    int(v.get("views", 0)), int(v.get("likes", 0)), int(v.get("comments", 0)),
                    v.get("topic", (topics[0] if topics else "General")),
                    _classify_title_pattern(title), v.get("thumbnail_style", "high_contrast"), v.get("url", ""),
                ),
            )
        return self.get_competitor_dashboard(ch["id"])

    def add_competitor_video(self, competitor_id: str, title: str, views: int, topic: str = "General", duration_seconds: int = 600, likes: int = 0, comments: int = 0, url: str = "") -> dict[str, Any]:
        vid = f"cv_{uuid.uuid4().hex[:10]}"
        safe_title = sanitize_untrusted_text(title, 200)
        self.db.execute(
            """
            INSERT INTO competitor_videos (
                id, competitor_id, title, published_at, duration_seconds, views,
                likes, comments, topic, title_pattern, url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (vid, competitor_id, safe_title, utc_now_iso(), duration_seconds, views, likes, comments, topic, _classify_title_pattern(safe_title), url),
        )
        # Recompute competitor average public views
        self.db.execute(
            "UPDATE competitors SET avg_views = (SELECT COALESCE(AVG(views), 0) FROM competitor_videos WHERE competitor_id = ?), last_analyzed_at = ? WHERE id = ?",
            (competitor_id, utc_now_iso(), competitor_id),
        )
        return {"id": vid, "competitor_id": competitor_id, "title": safe_title}

    def fetch_public_rss_videos(self, competitor_id: str, youtube_channel_id: str) -> dict[str, Any]:
        """Fetches strictly public uploads via official YouTube public Atom RSS feed (zero quota, public only)."""
        youtube_channel_id = youtube_channel_id.strip()
        if not re.fullmatch(r"UC[\w-]{22}", youtube_channel_id, re.ASCII):
            return {"imported":0,"error":"Provide a valid UC channel ID"}
        if not self.db.fetch_one("SELECT 1 FROM competitors WHERE id=?", (competitor_id,)):
            return {"imported":0,"error":"Unknown competitor"}
        from datetime import datetime,timezone
        key = f"feed:{competitor_id}"
        previous=self.db.get_setting(key) or {}
        now=datetime.now(timezone.utc)
        if previous.get("channel") == youtube_channel_id and now.timestamp()-previous.get("time",0)<1800:
            return {"imported":0,"cached":True}
        feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={youtube_channel_id.strip()}"
        imported = 0
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.get(feed_url)
                r.raise_for_status()
            root = ET.fromstring(r.text)
            ns = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
            for entry in root.findall("atom:entry", ns)[:15]:
                vid = entry.findtext("yt:videoId", default="", namespaces=ns)
                title = sanitize_untrusted_text(entry.findtext("atom:title", default="", namespaces=ns), 200)
                pub = entry.findtext("atom:published", default=utc_now_iso(), namespaces=ns)
                stats_el = entry.find("media:group/media:community/media:statistics", ns)
                views = int(stats_el.attrib.get("views", "0")) if stats_el is not None else 0
                if vid and title:
                    self.db.execute(
                        """
                        INSERT INTO competitor_videos (id, competitor_id, title, published_at, views, topic, title_pattern, url)
                        VALUES (?, ?, ?, ?, ?, 'Public Feed', ?, ?)
                        ON CONFLICT(id) DO UPDATE SET views = excluded.views, title = excluded.title
                        """,
                        (f"{competitor_id}_{vid}", competitor_id, title, pub, views, _classify_title_pattern(title), f"https://www.youtube.com/watch?v={vid}"),
                    )
                    imported += 1
        except Exception as exc:
            return {"imported": 0, "error": str(exc), "feed_url": feed_url}
        self.db.execute(
            "UPDATE competitors SET avg_views = (SELECT COALESCE(AVG(views), 0) FROM competitor_videos WHERE competitor_id = ?), last_analyzed_at = ? WHERE id = ?",
            (competitor_id, utc_now_iso(), competitor_id),
        )
        self.db.set_setting(key, {"channel":youtube_channel_id,"time":now.timestamp()})
        return {"imported": imported, "feed_url": feed_url}

    def delete_competitor(self, competitor_id: str) -> bool:
        self.db.execute("DELETE FROM competitors WHERE id = ?", (competitor_id,))
        return True

    def discover_trends(self, channel_id: str | None = None, custom_keywords: list[str] | None = None) -> list[dict[str, Any]]:
        """Discovers public emerging topics relevant to the channel's actual categories."""
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")
        videos = self.channel_service.get_videos(ch["id"])
        cats = list(dict.fromkeys([v.get("detected_topic") or "General" for v in videos]))[:4]
        keywords = custom_keywords or [c for c in cats if c not in ("General","Uncategorized")]

        discovered: list[dict[str, Any]] = []
        now = utc_now_iso()

        # Try fetching public Google News RSS for channel keywords (free, public, untrusted text sanitized)
        for kw in keywords[:3]:
            try:
                rss_url = f"https://news.google.com/rss/search?q={httpx.QueryParams({'q': kw})['q']}&hl=en-US&gl=US&ceid=US:en"
                with httpx.Client(timeout=5.0) as client:
                    r = client.get(rss_url)
                    if r.status_code == 200:
                        root = ET.fromstring(r.text)
                        for item in root.findall(".//item")[:2]:
                            headline = sanitize_untrusted_text(item.findtext("title", ""), 140)
                            link = item.findtext("link", "")
                            if headline:
                                discovered.append(
                                    {
                                        "topic": headline,
                                        "source": "Google News Public RSS",
                                        "source_url": link,
                                        "relevance_score": None,
                                        "saturation_level": "unknown",
                                        "summary": f"Public news signal matched to channel category '{kw}'.",
                                    }
                                )
            except Exception:
                pass

        for d in discovered:
            if self.db.fetch_one("SELECT 1 FROM trends WHERE channel_id=? AND source_url=?", (ch["id"],d["source_url"])):
                continue
            self.db.execute(
                """
                INSERT INTO trends (channel_id, topic, source, source_url, relevance_score, saturation_level, summary, detected_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ch["id"], d["topic"], d["source"], d["source_url"], d["relevance_score"], d["saturation_level"], d["summary"], now),
            )
        return self.list_trends(ch["id"])

    def list_trends(self, channel_id: str | None = None) -> list[dict[str, Any]]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return []
        return self.db.fetch_all("SELECT * FROM trends WHERE channel_id = ? ORDER BY id DESC LIMIT 20", (ch["id"],))

    def get_competitor_dashboard(self, channel_id: str | None = None) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return {"competitors": [], "content_gaps": [], "title_patterns": [], "trends": [], "privacy_notice": ""}

        comps = self.db.fetch_all("SELECT * FROM competitors WHERE channel_id = ? ORDER BY avg_views DESC", (ch["id"],))
        my_videos = self.channel_service.get_videos(ch["id"])
        my_topics = {(v.get("detected_topic") or "").lower() for v in my_videos}

        comp_topic_map: dict[str, list[int]] = {}
        pattern_counts: dict[str, int] = {}

        for c in comps:
            c["topics"] = json.loads(c.get("topics_json") or "[]")
            vids = self.db.fetch_all("SELECT * FROM competitor_videos WHERE competitor_id = ? ORDER BY views DESC", (c["id"],))
            c["videos"] = vids
            for v in vids:
                tp = v.get("topic") or "General"
                if tp != "Public Feed":
                    comp_topic_map.setdefault(tp, []).append(int(v.get("views", 0)))
                pat = v.get("title_pattern") or "Other"
                pattern_counts[pat] = pattern_counts.get(pat, 0) + 1

        content_gaps = []
        for topic, vlist in comp_topic_map.items():
            covered = topic.lower() in my_topics
            content_gaps.append(
                {
                    "topic": topic,
                    "competitor_video_count": len(vlist),
                    "competitor_avg_views": round(sum(vlist) / max(1, len(vlist)), 1),
                    "covered_on_your_channel": covered,
                    "opportunity_type": "Differentiate / Deepen" if covered else "Unexplored Content Gap",
                }
            )
        content_gaps.sort(key=lambda x: (x["covered_on_your_channel"], -x["competitor_avg_views"]))

        return {
            "competitors": comps,
            "content_gaps": content_gaps,
            "title_patterns": [{"pattern": k, "count": v} for k, v in sorted(pattern_counts.items(), key=lambda x: x[1], reverse=True)],
            "trends": self.list_trends(ch["id"]),
            "privacy_notice": "Competitor analysis uses strictly public metadata (titles, public views, upload cadence). Private competitor CTR, retention, demographics, and revenue are never fabricated or accessed.",
        }
