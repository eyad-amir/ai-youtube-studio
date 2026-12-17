"""Intelligent Content Strategy Engine: TF-IDF clustering & 12-factor Opportunity Scoring."""
from __future__ import annotations

import json
import statistics
from typing import Any

from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer

from app.database import Database, utc_now_iso
from app.services.channel_service import ChannelService
from app.services.memory_service import MemoryService

DEFAULT_OPPORTUNITY_WEIGHTS: dict[str, float] = {
    "historical_performance": 0.16,
    "audience_relevance": 0.14,
    "search_trend_signal": 0.10,
    "competition_inverse": 0.08,
    "subscriber_conversion": 0.12,
    "watch_time_potential": 0.10,
    "production_ease": 0.06,
    "content_freshness": 0.06,
    "estimated_time_efficiency": 0.04,
    "topic_unsaturated": 0.05,
    "originality_potential": 0.05,
    "confidence_quality": 0.04,
}


def recommend_template_for_topic(topic: str, category: str, fmt: str) -> str:
    if fmt == "short":
        return "youtube_shorts"
    blob = f"{topic} {category}".lower()
    if any(k in blob for k in ("gpu", "rtx", "rx ", "vs", "benchmark", "hardware", "pc", "كارت", "تجميعة", "مقارنة")):
        return "gpu_tech_comparison"
    if any(k in blob for k in ("story", "character", "lore", "قصة", "شخصية", "red dead", "god of war", "last of us")):
        return "gaming_character_story"
    if any(k in blob for k in ("top ", "rank", "best ", "أفضل", "ترتيب")):
        return "ranking_comparison"
    if any(k in blob for k in ("news", "update", "أخبار", "تسريبات")):
        return "tech_news"
    return "educational_documentary"


class StrategyService:
    def __init__(self, database: Database):
        self.db = database
        self.channel_service = ChannelService(database)
        self.memory_service = MemoryService(database)

    def get_weights(self) -> dict[str, float]:
        saved = self.db.get_setting("opportunity_weights")
        if isinstance(saved, dict):
            merged = dict(DEFAULT_OPPORTUNITY_WEIGHTS)
            merged.update({k: float(v) for k, v in saved.items() if k in merged})
            return merged
        return dict(DEFAULT_OPPORTUNITY_WEIGHTS)

    def update_weights(self, weights: dict[str, float]) -> dict[str, float]:
        current = self.get_weights()
        for k, v in weights.items():
            if k in current:
                current[k] = max(0.0, min(1.0, float(v)))
        total = sum(current.values()) or 1.0
        normalized = {k: round(v / total, 4) for k, v in current.items()}
        self.db.set_setting("opportunity_weights", normalized)
        return normalized

    def classify_channel_videos(self, channel_id: str | None = None) -> dict[str, Any]:
        """Automatically discovers content clusters from video titles, descriptions, tags, and transcripts."""
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")
        videos = self.channel_service.get_videos(ch["id"])
        if len(videos) < 3:
            return {"channel_id": ch["id"], "clusters": [], "videos_classified": len(videos)}

        corpus = [
            f"{v['title']} {v.get('description', '')} {' '.join(v.get('tags', []))} {(v.get('transcript_text') or '')[:500]}"
            for v in videos
        ]
        n_clusters = min(5, max(2, len(videos) // 3))
        vec = TfidfVectorizer(max_features=300, ngram_range=(1, 2), min_df=1)
        matrix = vec.fit_transform(corpus)
        km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = km.fit_predict(matrix)
        feature_names = vec.get_feature_names_out()

        clusters_summary: list[dict[str, Any]] = []
        for cid in range(n_clusters):
            idxs = [i for i, lbl in enumerate(labels) if lbl == cid]
            if not idxs:
                continue
            centroid = km.cluster_centers_[cid]
            top_terms = [feature_names[j] for j in centroid.argsort()[-3:][::-1]]
            # Preserve informative existing topic if uniform, else auto-name from top TF-IDF terms
            existing_topics = [videos[i].get("detected_topic") for i in idxs if videos[i].get("detected_topic") not in (None, "", "Uncategorized")]
            if existing_topics and len(set(existing_topics)) == 1:
                cluster_label = existing_topics[0]
            else:
                cluster_label = " / ".join(t.title() for t in top_terms[:2]) or f"Cluster {cid + 1}"

            for i in idxs:
                vid = videos[i]["id"]
                keep_topic = videos[i].get("detected_topic")
                new_topic = keep_topic if keep_topic and keep_topic != "Uncategorized" else cluster_label
                self.db.execute(
                    "UPDATE videos SET cluster_id = ?, detected_topic = ? WHERE id = ?",
                    (int(cid), new_topic, vid),
                )

            cluster_vids = [videos[i] for i in idxs]
            clusters_summary.append(
                {
                    "cluster_id": int(cid),
                    "label": cluster_label,
                    "top_terms": top_terms,
                    "video_count": len(cluster_vids),
                    "avg_views_per_day": round(statistics.mean([v["views_per_day"] for v in cluster_vids]), 2),
                }
            )

        top_cats = [c["label"] for c in sorted(clusters_summary, key=lambda x: x["avg_views_per_day"], reverse=True)]
        self.memory_service.initialize_from_channel(ch["id"], ch["title"], top_cats)
        return {"channel_id": ch["id"], "clusters": clusters_summary, "videos_classified": len(videos)}

    def _compute_opportunity_score(self, factors: dict[str, float], weights: dict[str, float]) -> float:
        score = sum(max(0.0, min(100.0, factors.get(k, 50.0))) * w for k, w in weights.items())
        return round(score, 1)

    def _classify_tier(self, score: float, historical_factor: float) -> str:
        if score >= 78:
            return "High Priority"
        if score >= 68:
            return "Continue"
        if score >= 56:
            return "Experiment"
        if historical_factor < 40:
            return "Reconsider"
        return "Low Priority"

    def generate_recommendations(self, channel_id: str | None = None, count: int = 8) -> list[dict[str, Any]]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No active channel.")
        videos = self.channel_service.get_videos(ch["id"])
        if not videos:
            raise ValueError("Import channel videos before generating strategy recommendations.")

        self.classify_channel_videos(ch["id"])
        videos = self.channel_service.get_videos(ch["id"])
        weights = self.get_weights()

        # Check channel memory for rejected titles/categories & preferred language
        memories = self.memory_service.list_memories(ch["id"])
        rejected_titles = {
            (m["value"].get("title", "").lower() if isinstance(m["value"], dict) else "")
            for m in memories
            if m["memory_type"] == "decision_history" and isinstance(m["value"], dict) and m["value"].get("decision") == "rejected"
        }
        pref_lang = "en"
        for m in memories:
            if m["key"] == "preferred_language" and isinstance(m["value"], str):
                pref_lang = m["value"]

        # Detect if channel titles are mostly Arabic
        ar_count = sum(1 for v in videos if any("\u0600" <= c <= "\u06FF" for c in v["title"]))
        use_arabic = ar_count >= len(videos) / 2 or pref_lang.startswith("ar")

        median_vpd = statistics.median([v["views_per_day"] for v in videos]) or 1.0
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for v in videos:
            by_cat.setdefault(v.get("detected_topic") or "General", []).append(v)

        cat_stats = []
        for cat, items in by_cat.items():
            avg_vpd = statistics.mean([x["views_per_day"] for x in items])
            avg_wt = statistics.mean([x["watch_time_minutes"] for x in items])
            t_views = sum(x["views"] for x in items)
            t_subs = sum(x["subscribers_gained"] for x in items)
            sub_1k = (t_subs / max(1, t_views)) * 1000.0
            cat_stats.append(
                {
                    "category": cat,
                    "count": len(items),
                    "avg_vpd": avg_vpd,
                    "rel_vpd": avg_vpd / max(0.1, median_vpd),
                    "avg_wt": avg_wt,
                    "sub_1k": sub_1k,
                    "best_video": max(items, key=lambda x: x["views_per_day"]),
                }
            )
        cat_stats.sort(key=lambda x: x["rel_vpd"] * 0.6 + (x["sub_1k"] / 20.0) * 0.4, reverse=True)

        # Pull competitor gaps & trends if present
        trends = self.db.fetch_all("SELECT * FROM trends WHERE channel_id = ? ORDER BY relevance_score DESC LIMIT 4", (ch["id"],))
        comp_gaps = self.db.fetch_all(
            """
            SELECT cv.topic, COUNT(*) as cnt, AVG(cv.views) as avg_views
            FROM competitor_videos cv
            JOIN competitors c ON c.id = cv.competitor_id
            WHERE c.channel_id = ?
            GROUP BY cv.topic
            ORDER BY avg_views DESC LIMIT 3
            """,
            (ch["id"],),
        )

        # Clear older pending unapproved recs so fresh generation stays crisp
        self.db.execute("DELETE FROM content_recommendations WHERE channel_id = ? AND status = 'pending'", (ch["id"],))
        now = utc_now_iso()
        created: list[dict[str, Any]] = []

        def add_idea(
            title: str,
            category: str,
            fmt: str,
            duration_sec: int,
            factors: dict[str, float],
            evidence: list[str],
            effort: str,
            thumb_concept: str,
            hook: str,
            reasoning: str,
            confidence: str,
        ) -> None:
            if title.lower() in rejected_titles:
                return
            score = self._compute_opportunity_score(factors, weights)
            tier = self._classify_tier(score, factors["historical_performance"])
            tmpl = recommend_template_for_topic(title, category, fmt)
            rec_id = self.db.execute(
                """
                INSERT INTO content_recommendations (
                    channel_id, title, category, recommended_format, recommended_duration_sec,
                    recommended_template, opportunity_score, priority_tier, confidence,
                    score_breakdown_json, supporting_evidence_json, estimated_effort,
                    thumbnail_concept, opening_hook, reasoning, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    ch["id"], title, category, fmt, duration_sec, tmpl, score, tier, confidence,
                    json.dumps(factors), json.dumps(evidence, ensure_ascii=False), effort,
                    thumb_concept, hook, reasoning, now, now,
                ),
            )
            created.append(
                {
                    "id": rec_id,
                    "channel_id": ch["id"],
                    "title": title,
                    "category": category,
                    "recommended_format": fmt,
                    "recommended_duration_sec": duration_sec,
                    "recommended_template": tmpl,
                    "opportunity_score": score,
                    "priority_tier": tier,
                    "confidence": confidence,
                    "score_breakdown": factors,
                    "supporting_evidence": evidence,
                    "estimated_effort": effort,
                    "thumbnail_concept": thumb_concept,
                    "opening_hook": hook,
                    "reasoning": reasoning,
                    "status": "pending",
                }
            )

        # 1. Sequels & deep-dives on top-performing categories
        for idx, cs in enumerate(cat_stats[:3]):
            bv = cs["best_video"]
            hist_score = min(98.0, max(25.0, 50.0 * cs["rel_vpd"]))
            sub_score = min(96.0, max(25.0, cs["sub_1k"] * 4.2))
            wt_score = min(95.0, 60.0 + (cs["avg_wt"] / 10000.0))

            if use_arabic:
                title = f"الجزء الثاني / التحديث الشامل: {cs['category']} — تحليل أعمق بناءً على نجاح ({bv['title'][:42]})"
                hook = f"فيديو {bv['title'][:38]} حقق تفاعل كبير جداً، والنهاردة بنكمل الصورة بالأرقام والمصادر المحدثة."
                thumb = f"تباين عالي + مقارنة بصرية + 3 كلمات واضحة عن {cs['category']}"
                reason = f"هذه الفئة تتفوق على متوسط القناة بمعدل {cs['rel_vpd']:.1f}x وتحول {cs['sub_1k']:.1f} مشترك لكل 1000 مشاهدة. النتائج المتوقعة تقديرية وليست مضمونة."
            else:
                title = f"{cs['category']} Deep Dive & 2026 Follow-Up (Building on {bv['title'][:38]})"
                hook = f"After seeing how strongly viewers responded to {bv['title'][:36]}, we tested the biggest unanswered question."
                thumb = f"High-contrast split comparison + 4-word curiosity headline for {cs['category']}"
                reason = f"'{cs['category']}' outperforms channel median pace by {cs['rel_vpd']:.1f}x with {cs['sub_1k']:.1f} subs/1k views. Estimates are evidence-guided, not guaranteed."

            factors = {
                "historical_performance": round(hist_score, 1),
                "audience_relevance": round(min(96.0, 68.0 + idx * -4 + cs["rel_vpd"] * 12), 1),
                "search_trend_signal": 76.0,
                "competition_inverse": 64.0,
                "subscriber_conversion": round(sub_score, 1),
                "watch_time_potential": round(wt_score, 1),
                "production_ease": 74.0,
                "content_freshness": 82.0,
                "estimated_time_efficiency": 72.0,
                "topic_unsaturated": 68.0,
                "originality_potential": 84.0,
                "confidence_quality": 85.0 if cs["count"] >= 3 else 62.0,
            }
            add_idea(
                title=title,
                category=cs["category"],
                fmt="long_form",
                duration_sec=660,
                factors=factors,
                evidence=[
                    f"Category avg velocity: {cs['avg_vpd']:.1f} views/day ({cs['rel_vpd']:.1f}x channel median)",
                    f"Subscriber conversion: {cs['sub_1k']:.1f} subs per 1,000 views across {cs['count']} videos",
                    f"Anchor video: '{bv['title']}' ({bv['views']:,} views)",
                ],
                effort="Medium (3–5 hours local studio production)",
                thumb_concept=thumb,
                hook=hook,
                reasoning=reason,
                confidence="high" if cs["count"] >= 3 else "medium",
            )

            # Paired High-Reach Short funneling into the long-form topic
            if idx < 2:
                short_title = (
                    f"حقيقة سريعة عن {cs['category']} في 50 ثانية #Shorts"
                    if use_arabic
                    else f"The 50-Second {cs['category']} Breakdown Most People Miss #Shorts"
                )
                short_factors = dict(factors)
                short_factors["production_ease"] = 92.0
                short_factors["estimated_time_efficiency"] = 94.0
                short_factors["watch_time_potential"] = 58.0
                add_idea(
                    title=short_title,
                    category=cs["category"],
                    fmt="short",
                    duration_sec=50,
                    factors=short_factors,
                    evidence=[
                        f"Designed as a fast top-of-funnel feeder into your strongest category '{cs['category']}'.",
                        "Vertical 9:16 format with synchronized dynamic captions.",
                    ],
                    effort="Low (30–45 mins local render)",
                    thumb_concept="Bold first-frame vertical hook title with high-contrast accent",
                    hook="Open immediately with the core surprising stat or visual contrast in the first 1.5 seconds.",
                    reasoning="Pairs high Shorts discovery with your highest-converting long-form niche.",
                    confidence="medium",
                )

        # 2. Trend & Competitor Gap Experiment ideas
        for t in trends[:2]:
            factors = {
                "historical_performance": 62.0,
                "audience_relevance": round(float(t.get("relevance_score", 0.7)) * 100, 1),
                "search_trend_signal": 90.0,
                "competition_inverse": 70.0 if t.get("saturation_level") != "high" else 42.0,
                "subscriber_conversion": 66.0,
                "watch_time_potential": 70.0,
                "production_ease": 75.0,
                "content_freshness": 95.0,
                "estimated_time_efficiency": 74.0,
                "topic_unsaturated": 78.0 if t.get("saturation_level") == "low" else 58.0,
                "originality_potential": 82.0,
                "confidence_quality": 60.0,
            }
            add_idea(
                title=f"Trend Analysis: {t['topic']}" if not use_arabic else f"تحليل ترند: {t['topic']} — الصورة الكاملة بالمصادر",
                category=cat_stats[0]["category"] if cat_stats else "Trending",
                fmt="long_form",
                duration_sec=480,
                factors=factors,
                evidence=[f"Trend detected via {t['source']} (saturation: {t['saturation_level']})"],
                effort="Medium (timely research + data graphics)",
                thumb_concept="Clean data-focused badge + bold headline",
                hook="Explain why this trend matters specifically to your audience right now.",
                reasoning="Timely experimental topic aligned with emerging search interest; lower historical confidence.",
                confidence="medium",
            )

        for g in comp_gaps[:1]:
            factors = {
                "historical_performance": 55.0,
                "audience_relevance": 74.0,
                "search_trend_signal": 78.0,
                "competition_inverse": 68.0,
                "subscriber_conversion": 65.0,
                "watch_time_potential": 72.0,
                "production_ease": 70.0,
                "content_freshness": 80.0,
                "estimated_time_efficiency": 68.0,
                "topic_unsaturated": 76.0,
                "originality_potential": 86.0,
                "confidence_quality": 58.0,
            }
            add_idea(
                title=f"Original Take on Underserved Topic: {g['topic']}",
                category=g["topic"],
                fmt="long_form",
                duration_sec=600,
                factors=factors,
                evidence=[f"Competitor public average: {g['avg_views']:,.0f} views across {g['cnt']} public videos; gap in your library."],
                effort="Medium",
                thumb_concept="Original differentiated angle — avoid imitating competitor layouts",
                hook="Address the specific angle competitors skipped using verified evidence.",
                reasoning="Public competitor gap opportunity with room for original differentiation.",
                confidence="low",
            )

        # 3. Explicitly surface weak category as "Reconsider" so user gets full portfolio guidance
        if len(cat_stats) >= 3 and cat_stats[-1]["rel_vpd"] < 0.55:
            weak = cat_stats[-1]
            factors = {
                "historical_performance": round(max(15.0, weak["rel_vpd"] * 45.0), 1),
                "audience_relevance": 38.0,
                "search_trend_signal": 45.0,
                "competition_inverse": 45.0,
                "subscriber_conversion": round(min(50.0, weak["sub_1k"] * 4.0), 1),
                "watch_time_potential": 35.0,
                "production_ease": 65.0,
                "content_freshness": 50.0,
                "estimated_time_efficiency": 55.0,
                "topic_unsaturated": 40.0,
                "originality_potential": 50.0,
                "confidence_quality": 70.0 if weak["count"] >= 2 else 45.0,
            }
            add_idea(
                title=f"[Reconsider Category] {weak['category']} — Pause or Reformat",
                category=weak["category"],
                fmt="long_form",
                duration_sec=480,
                factors=factors,
                evidence=[
                    f"Historically averaged {weak['avg_vpd']:.1f} views/day ({weak['rel_vpd']:.2f}x channel median)",
                    f"Low subscriber conversion: {weak['sub_1k']:.1f} subs per 1,000 views.",
                ],
                effort="Not recommended unless tied to core niche",
                thumb_concept="N/A — reconsider category allocation",
                hook="Only produce if directly bridged to your top-performing audience interest.",
                reasoning="Data shows significantly weaker velocity & subscriber conversion than your core categories.",
                confidence="medium" if weak["count"] >= 2 else "low",
            )

        created.sort(key=lambda x: x["opportunity_score"], reverse=True)
        return created[:count]

    def list_recommendations(self, channel_id: str | None = None) -> list[dict[str, Any]]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return []
        rows = self.db.fetch_all(
            "SELECT * FROM content_recommendations WHERE channel_id = ? ORDER BY opportunity_score DESC",
            (ch["id"],),
        )
        for r in rows:
            r["score_breakdown"] = json.loads(r.get("score_breakdown_json") or "{}")
            r["supporting_evidence"] = json.loads(r.get("supporting_evidence_json") or "[]")
        return rows

    def update_recommendation_status(self, rec_id: int, status: str, feedback: str = "") -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM content_recommendations WHERE id = ?", (rec_id,))
        if not row:
            raise ValueError(f"Recommendation not found: {rec_id}")
        self.db.execute(
            "UPDATE content_recommendations SET status = ?, user_feedback = ?, updated_at = ? WHERE id = ?",
            (status, feedback, utc_now_iso(), rec_id),
        )
        if status in ("approved", "rejected"):
            self.memory_service.record_recommendation_decision(
                row["channel_id"], row["title"], row["category"], status, feedback
            )
        updated = self.db.fetch_one("SELECT * FROM content_recommendations WHERE id = ?", (rec_id,))
        assert updated is not None
        updated["score_breakdown"] = json.loads(updated.get("score_breakdown_json") or "{}")
        updated["supporting_evidence"] = json.loads(updated.get("supporting_evidence_json") or "[]")
        return updated
