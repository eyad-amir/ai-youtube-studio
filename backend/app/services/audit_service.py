"""Comprehensive Evidence-Based Channel Audit Engine (Facts vs Hypotheses + Confidence)."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from typing import Any

from app.database import Database, utc_now_iso
from app.services.channel_service import ChannelService


class AuditService:
    def __init__(self, database: Database):
        self.db = database
        self.channel_service = ChannelService(database)

    def run_audit(self, channel_id: str | None = None) -> dict[str, Any]:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            raise ValueError("No channel connected. Connect via Google OAuth, import Studio CSV, or load the labeled demo channel.")
        videos = self.channel_service.get_videos(ch["id"])
        if not videos:
            raise ValueError("Channel has no imported videos to audit yet.")

        # 1. Branding assessment (observed facts)
        branding_checks = [
            {"item": "Channel Name", "present": bool(ch.get("title")), "value": ch.get("title", "")},
            {"item": "Handle", "present": bool(ch.get("handle")), "value": ch.get("handle", "")},
            {"item": "Channel Description (>50 chars)", "present": len((ch.get("description") or "").strip()) >= 50, "value": f"{len((ch.get('description') or '').strip())} chars"},
            {"item": "Profile Picture", "present": bool(ch.get("thumbnail_url")), "value": "Set" if ch.get("thumbnail_url") else "Not imported/missing"},
            {"item": "Channel Banner", "present": bool(ch.get("banner_url")), "value": "Set" if ch.get("banner_url") else "Not imported/missing"},
        ]
        branding_score = round((sum(1 for b in branding_checks if b["present"]) / len(branding_checks)) * 100)

        # 2. Upload frequency & consistency
        pub_dates: list[datetime] = []
        for v in videos:
            try:
                dt = datetime.fromisoformat(str(v.get("published_at", "")).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                pub_dates.append(dt)
            except Exception:
                pass
        pub_dates.sort()
        gaps = [(pub_dates[i] - pub_dates[i - 1]).total_seconds() / 86400.0 for i in range(1, len(pub_dates))]
        avg_gap_days = round(statistics.mean(gaps), 1) if gaps else None
        gap_stdev = round(statistics.stdev(gaps), 1) if len(gaps) >= 2 else 0.0
        consistency = "high" if (avg_gap_days and gap_stdev <= max(2.0, avg_gap_days * 0.35)) else (
            "moderate" if (avg_gap_days and gap_stdev <= max(5.0, avg_gap_days * 0.7)) else "inconsistent"
        )

        # 3. Normalized performance stats
        vpd_list = [v["views_per_day"] for v in videos]
        median_vpd = statistics.median(vpd_list) if vpd_list else 1.0
        median_views = statistics.median([v["views"] for v in videos]) if videos else 1.0

        sorted_by_perf = sorted(videos, key=lambda x: x["views_per_day"], reverse=True)
        top_videos = sorted_by_perf[:5]
        underperforming = sorted(videos, key=lambda x: x["views_per_day"])[:5]

        # 4. Category analysis
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for v in videos:
            by_cat.setdefault(v.get("detected_topic") or "Uncategorized", []).append(v)

        category_verdicts: list[dict[str, Any]] = []
        for cat, items in by_cat.items():
            avg_vpd = statistics.mean([x["views_per_day"] for x in items])
            avg_wt = statistics.mean([x["watch_time_minutes"] for x in items])
            t_views = sum(x["views"] for x in items)
            t_subs = sum(x["subscribers_gained"] for x in items)
            sub_per_1k = (t_subs / max(1, t_views)) * 1000.0
            ctr_items = [x["ctr_percent"] for x in items if x.get("ctr_percent") is not None]
            avg_ctr = round(statistics.mean(ctr_items), 2) if ctr_items else None
            rel_perf = avg_vpd / max(0.1, median_vpd)
            conf = "high" if len(items) >= 4 else ("medium" if len(items) >= 2 else "low")

            if len(items) < 3 or any(x["age_days"] is None for x in items):
                action = "Insufficient Data"
                conf = "low"
            elif rel_perf >= 1.15 and sub_per_1k >= 12.0:
                action = "Continue & Double Down"
            elif rel_perf >= 0.9:
                action = "Continue / Optimize"
            elif rel_perf >= 0.65:
                action = "Test with Clearer Angle"
            else:
                action = "Reduce / Reconsider"

            category_verdicts.append(
                {
                    "category": cat,
                    "video_count": len(items),
                    "avg_views": round(t_views / len(items), 1),
                    "avg_views_per_day": round(avg_vpd, 2),
                    "avg_watch_time_minutes": round(avg_wt, 1),
                    "subscriber_conversion_per_1k": round(sub_per_1k, 2),
                    "avg_ctr_percent": avg_ctr,
                    "relative_to_channel_median": round(rel_perf, 2),
                    "recommendation": action,
                    "confidence": conf,
                }
            )
        category_verdicts.sort(key=lambda x: x["relative_to_channel_median"], reverse=True)

        # 5. Format analysis (Shorts vs Long-form)
        long_vids = [v for v in videos if v["format"] == "long_form"]
        short_vids = [v for v in videos if v["format"] == "short"]
        long_sub_rate = (sum(v["subscribers_gained"] for v in long_vids) / max(1, sum(v["views"] for v in long_vids))) * 1000.0 if long_vids else 0.0
        short_sub_rate = (sum(v["subscribers_gained"] for v in short_vids) / max(1, sum(v["views"] for v in short_vids))) * 1000.0 if short_vids else 0.0

        # 6. Actionable video opportunities
        ctr_improvement_candidates = [
            {
                "video_id": v["id"],
                "title": v["title"],
                "views": v["views"],
                "ctr_percent": v.get("ctr_percent"),
                "reason": (
                    f"Low CTR ({v['ctr_percent']}%) despite {v.get('impressions', 0):,} impressions — test a clearer title & higher-contrast thumbnail."
                    if v.get("ctr_percent") is not None
                    else f"Below-median normalized pace ({v['views_per_day']}/day vs median {median_vpd:.1f}/day); import Studio CSV to verify CTR before changing thumbnail."
                ),
            }
            for v in videos
            if (v.get("ctr_percent") is not None and v["ctr_percent"] < 5.0)
            or (v.get("ctr_percent") is None and v["views_per_day"] < median_vpd * 0.55)
        ][:5]

        sequel_candidates = [
            {
                "video_id": v["id"],
                "title": v["title"],
                "category": v["detected_topic"],
                "views": v["views"],
                "subscribers_gained": v["subscribers_gained"],
                "views_per_day": v["views_per_day"],
                "reason": f"Outperforms channel median by {v['views_per_day']/max(0.1, median_vpd):.1f}x with {v['sub_conversion_per_1k']} subs/1k views.",
            }
            for v in top_videos
            if v["views"] >= median_views and v["format"] == "long_form"
        ][:4]

        # 7. Strengths & Weaknesses separating OBSERVED FACTS vs HYPOTHESES
        strengths: list[dict[str, Any]] = []
        weaknesses: list[dict[str, Any]] = []

        if category_verdicts:
            best_cat = category_verdicts[0]
            strengths.append(
                {
                    "title": f"Strong core performance in '{best_cat['category']}'",
                    "evidence_type": "observed_fact",
                    "confidence": best_cat["confidence"],
                    "supporting_data": f"{best_cat['video_count']} videos averaging {best_cat['avg_views']:,.0f} views ({best_cat['relative_to_channel_median']}x channel median) and {best_cat['subscriber_conversion_per_1k']} subs/1k views.",
                }
            )
            worst_cat = category_verdicts[-1]
            if worst_cat["relative_to_channel_median"] < 0.65 and len(category_verdicts) > 1:
                weaknesses.append(
                    {
                        "title": f"Underperforming content category: '{worst_cat['category']}'",
                        "evidence_type": "observed_fact",
                        "confidence": worst_cat["confidence"],
                        "supporting_data": f"{worst_cat['video_count']} videos averaging {worst_cat['avg_views']:,.0f} views ({worst_cat['relative_to_channel_median']}x median), dragging down average channel velocity.",
                    }
                )
                weaknesses.append(
                    {
                        "title": "Potential audience-niche dilution across unrelated categories",
                        "evidence_type": "hypothesis",
                        "confidence": "medium",
                        "supporting_data": f"Top category '{best_cat['category']}' converts at {best_cat['subscriber_conversion_per_1k']} subs/1k while '{worst_cat['category']}' converts at {worst_cat['subscriber_conversion_per_1k']} subs/1k; subscribers from one segment may skip uploads in the other.",
                    }
                )

        if long_vids and short_vids:
            if long_sub_rate > short_sub_rate * 1.5:
                strengths.append(
                    {
                        "title": "Long-form videos drive substantially stronger subscriber loyalty",
                        "evidence_type": "observed_fact",
                        "confidence": "high" if len(long_vids) >= 5 else "medium",
                        "supporting_data": f"Long-form converts {long_sub_rate:.1f} subs/1k views vs Shorts at {short_sub_rate:.1f} subs/1k views.",
                    }
                )
            if statistics.mean([x["views"] for x in short_vids]) > statistics.mean([x["views"] for x in long_vids]):
                strengths.append(
                    {
                        "title": "Shorts generate broad top-of-funnel reach",
                        "evidence_type": "observed_fact",
                        "confidence": "medium",
                        "supporting_data": f"Shorts average {statistics.mean([x['views'] for x in short_vids]):,.0f} views/video — useful for feeding viewers into long-form series.",
                    }
                )

        if consistency == "inconsistent":
            weaknesses.append(
                {
                    "title": "Irregular upload cadence",
                    "evidence_type": "observed_fact",
                    "confidence": "high" if len(gaps) >= 5 else "medium",
                    "supporting_data": f"Average gap between uploads is {avg_gap_days} days with standard deviation of {gap_stdev} days.",
                }
            )

        if branding_score < 80:
            weaknesses.append(
                {
                    "title": "Incomplete channel branding signals",
                    "evidence_type": "observed_fact",
                    "confidence": "high",
                    "supporting_data": f"Branding completeness is {branding_score}%. Check channel description, banner, and profile picture.",
                }
            )

        has_ctr = any(v.get("ctr_percent") is not None for v in videos)
        if not has_ctr:
            weaknesses.append(
                {
                    "title": "Impressions & CTR data not yet imported",
                    "evidence_type": "observed_fact",
                    "confidence": "high",
                    "supporting_data": "Official YouTube Analytics API does not expose video-level Impressions/CTR. Import YouTube Studio CSV to unlock thumbnail/title diagnostics without guesswork.",
                }
            )

        # Niche consistency conclusion
        strong_cats = [c for c in category_verdicts if c["relative_to_channel_median"] >= 0.85]
        niche_focus = {
            "total_categories_detected": len(category_verdicts),
            "strong_categories": [c["category"] for c in strong_cats],
            "should_narrow_niche": len(category_verdicts) >= 4 and len(strong_cats) <= 2,
            "evidence_type": "hypothesis",
            "confidence": "medium" if len(videos) >= 8 else "low",
            "explanation": (
                f"Focus 75–85% of production on {', '.join(c['category'] for c in strong_cats[:2])} while pruning low-performing off-topic uploads."
                if len(strong_cats) >= 1 and len(category_verdicts) > len(strong_cats)
                else "Your current categories perform relatively evenly; keep monitoring subscriber conversion per category."
            ),
        }

        report = {
            "channel_id": ch["id"],
            "channel_title": ch["title"],
            "is_demo": ch["is_demo"],
            "data_source": ch["data_source"],
            "generated_at": utc_now_iso(),
            "sample_size_videos": len(videos),
            "data_transparency": {
                "api_metrics_present": True,
                "ctr_impressions_present": has_ctr,
                "retention_present": any(v.get("avg_percentage_viewed") is not None for v in videos),
                "note": "Observed facts are computed directly from imported metrics; strategic interpretations are explicitly labeled as hypotheses with confidence levels.",
            },
            "branding": {"score_pct": branding_score, "checks": branding_checks},
            "upload_schedule": {
                "avg_days_between_uploads": avg_gap_days,
                "gap_stdev_days": gap_stdev,
                "consistency": consistency,
            },
            "strengths": strengths,
            "weaknesses": weaknesses,
            "category_verdicts": category_verdicts,
            "niche_focus": niche_focus,
            "top_videos": top_videos,
            "underperforming_videos": underperforming,
            "title_thumbnail_opportunities": ctr_improvement_candidates,
            "sequel_and_revival_candidates": sequel_candidates,
            "format_insights": {
                "long_form_count": len(long_vids),
                "shorts_count": len(short_vids),
                "long_form_sub_conversion_per_1k": round(long_sub_rate, 2),
                "shorts_sub_conversion_per_1k": round(short_sub_rate, 2),
            },
        }

        summary = {
            "videos_audited": len(videos),
            "branding_score": branding_score,
            "consistency": consistency,
            "top_category": category_verdicts[0]["category"] if category_verdicts else "N/A",
            "strengths_count": len(strengths),
            "weaknesses_count": len(weaknesses),
        }
        audit_id = self.db.execute(
            "INSERT INTO channel_audits (channel_id, created_at, is_demo, summary_json, report_json) VALUES (?, ?, ?, ?, ?)",
            (ch["id"], report["generated_at"], 1 if ch["is_demo"] else 0, json.dumps(summary), json.dumps(report, ensure_ascii=False)),
        )
        report["audit_id"] = audit_id
        return report

    def get_latest_audit(self, channel_id: str | None = None) -> dict[str, Any] | None:
        ch = self.channel_service.get_active_channel(channel_id)
        if not ch:
            return None
        row = self.db.fetch_one(
            "SELECT * FROM channel_audits WHERE channel_id = ? ORDER BY id DESC LIMIT 1",
            (ch["id"],),
        )
        if not row:
            return None
        rep = json.loads(row["report_json"])
        rep["audit_id"] = row["id"]
        return rep
