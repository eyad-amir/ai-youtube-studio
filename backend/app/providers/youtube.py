"""Official Google OAuth 2.0, YouTube Data & Analytics APIs, and Studio CSV fallback."""
from __future__ import annotations

import time
import hashlib
import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import settings
from app.core.security import vault
from app.database import Database, utc_now_iso

READONLY_SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"

ISO_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def parse_iso8601_duration(duration: str) -> int:
    if not duration:
        return 0
    m = ISO_DURATION_RE.match(duration.strip())
    if not m:
        return 0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


class YouTubeProvider:
    def __init__(self, database: Database):
        self.db = database
        self._pending_flows: dict[str, dict[str, Any]] = {}

    def save_client_config(self, client_id: str, client_secret: str, redirect_uri: str | None = None) -> dict[str, Any]:
        payload = {
            "web": {
                "client_id": client_id.strip(),
                "client_secret": client_secret.strip(),
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [redirect_uri or settings.google_redirect_uri],
            }
        }
        encrypted = vault.encrypt_dict(payload)
        self.db.execute(
            """
            INSERT INTO oauth_credentials (provider, encrypted_payload, scopes_json, account_email, updated_at)
            VALUES ('google_client_config', ?, '[]', NULL, ?)
            ON CONFLICT(provider) DO UPDATE SET encrypted_payload = excluded.encrypted_payload, updated_at = excluded.updated_at
            """,
            (encrypted, utc_now_iso()),
        )
        return {"configured": True, "redirect_uri": redirect_uri or settings.google_redirect_uri}

    def save_client_secret_json(self, raw_json: dict[str, Any]) -> dict[str, Any]:
        block = raw_json.get("web") or raw_json.get("installed")
        if not block or not block.get("client_id") or not block.get("client_secret"):
            raise ValueError("Invalid Google OAuth client_secret.json: missing client_id or client_secret.")
        return self.save_client_config(
            block["client_id"],
            block["client_secret"],
            settings.google_redirect_uri,
        )

    def get_client_config(self) -> dict[str, Any] | None:
        row = self.db.fetch_one("SELECT encrypted_payload FROM oauth_credentials WHERE provider = 'google_client_config'")
        if row:
            return vault.decrypt_dict(row["encrypted_payload"])
        if settings.google_client_id and settings.google_client_secret:
            return {
                "web": {
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [settings.google_redirect_uri],
                }
            }
        return None

    def get_oauth_status(self) -> dict[str, Any]:
        cfg = self.get_client_config()
        tok = self.db.fetch_one("SELECT scopes_json, account_email, updated_at FROM oauth_credentials WHERE provider = 'google_oauth_token'")
        scopes = json.loads(tok["scopes_json"]) if tok else []
        return {
            "client_configured": bool(cfg),
            "connected": bool(tok),
            "account_email": tok["account_email"] if tok else None,
            "scopes": scopes,
            "upload_scope_granted": UPLOAD_SCOPE in scopes,
            "redirect_uri": settings.google_redirect_uri,
            "updated_at": tok["updated_at"] if tok else None,
        }

    def start_oauth_flow(self, include_upload_scope: bool = False) -> dict[str, Any]:
        cfg = self.get_client_config()
        if not cfg:
            raise ValueError(
                "Google OAuth credentials are not configured yet. "
                "Add Client ID & Client Secret (or upload client_secret.json) in Settings -> YouTube Connection. "
                "See docs/GOOGLE_OAUTH_SETUP.md for step-by-step instructions."
            )
        from google_auth_oauthlib.flow import Flow

        scopes = list(READONLY_SCOPES)
        if include_upload_scope:
            scopes.append(UPLOAD_SCOPE)

        flow = Flow.from_client_config(cfg, scopes=scopes, redirect_uri=settings.google_redirect_uri)
        auth_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        now = time.monotonic()
        self._pending_flows = {k: v for k, v in self._pending_flows.items() if v["expires"] > now}
        self._pending_flows[state] = {"flow": flow, "scopes": scopes, "expires": now + 600}
        return {"authorization_url": auth_url, "state": state, "scopes": scopes}

    def complete_oauth_flow(self, code: str, state: str | None = None) -> dict[str, Any]:
        cfg = self.get_client_config()
        if not cfg:
            raise ValueError("Google OAuth client configuration missing.")

        pending = self._pending_flows.pop(state, None) if state else None
        if not pending or not code or pending["expires"] <= time.monotonic():
            raise ValueError("Invalid or expired OAuth state")
        scopes = pending["scopes"]
        flow = pending["flow"]
        flow.fetch_token(code=code)
        creds = flow.credentials
        token_dict = {
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": list(creds.granted_scopes or creds.scopes or scopes),
            "expiry": creds.expiry.isoformat() if creds.expiry else None,
        }
        self._store_token(token_dict)
        return {"connected": True, "scopes": token_dict["scopes"]}

    def _store_token(self, token_dict: dict[str, Any], account_email: str | None = None) -> None:
        encrypted = vault.encrypt_dict(token_dict)
        self.db.execute(
            """
            INSERT INTO oauth_credentials (provider, encrypted_payload, scopes_json, account_email, updated_at)
            VALUES ('google_oauth_token', ?, ?, ?, ?)
            ON CONFLICT(provider) DO UPDATE SET
                encrypted_payload = excluded.encrypted_payload,
                scopes_json = excluded.scopes_json,
                account_email = COALESCE(excluded.account_email, oauth_credentials.account_email),
                updated_at = excluded.updated_at
            """,
            (encrypted, json.dumps(token_dict.get("scopes", [])), account_email, utc_now_iso()),
        )

    def get_credentials(self):
        row = self.db.fetch_one("SELECT encrypted_payload FROM oauth_credentials WHERE provider = 'google_oauth_token'")
        if not row:
            return None
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        data = vault.decrypt_dict(row["encrypted_payload"])
        creds = Credentials(
            token=data.get("token"),
            refresh_token=data.get("refresh_token"),
            token_uri=data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            scopes=data.get("scopes", READONLY_SCOPES),
        )
        if data.get("expiry"):
            expiry = datetime.fromisoformat(data["expiry"])
            creds.expiry = expiry.astimezone(timezone.utc).replace(tzinfo=None) if expiry.tzinfo else expiry
        if creds.expired and not creds.refresh_token:
            raise ValueError("YouTube session expired. Please reconnect.")
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            data["token"] = creds.token
            data["expiry"] = creds.expiry.isoformat() if creds.expiry else None
            self._store_token(data)
        return creds

    def disconnect(self, delete_channel_data: bool = False) -> dict[str, Any]:
        if delete_channel_data:
            raise ValueError("Bulk deletion is disabled. Disconnect without deleting your history.")
        self._pending_flows.clear()
        self.db.execute("DELETE FROM oauth_credentials WHERE provider = 'google_oauth_token'")

        return {"disconnected": True, "channel_data_deleted": delete_channel_data}

    def sync_authenticated_channel(self, max_videos: int = 50) -> dict[str, Any]:
        """Pulls real channel metadata, uploads, and available YouTube Analytics metrics."""
        creds = self.get_credentials()
        if not creds:
            raise ValueError("No authenticated YouTube account connected. Complete OAuth login first.")

        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError

        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        ch_resp = yt.channels().list(part="snippet,statistics,contentDetails,brandingSettings", mine=True).execute()
        items = ch_resp.get("items", [])
        if not items:
            raise ValueError("Authenticated Google account has no YouTube channel associated with it.")

        ch = items[0]
        ch_id = ch["id"]
        snip = ch.get("snippet", {})
        stats = ch.get("statistics", {})
        branding = ch.get("brandingSettings", {}).get("image", {})
        uploads_pl = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")

        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO channels (
                id, title, handle, description, country, published_at, thumbnail_url, banner_url,
                subscriber_count, view_count, video_count, is_demo, data_source, raw_json, last_synced_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'youtube_api', ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, handle=excluded.handle, description=excluded.description,
                country=excluded.country, thumbnail_url=excluded.thumbnail_url, banner_url=excluded.banner_url,
                subscriber_count=excluded.subscriber_count, view_count=excluded.view_count,
                video_count=excluded.video_count, is_demo=0, data_source='youtube_api',
                raw_json=excluded.raw_json
            """,
            (
                ch_id,
                snip.get("title", "My Channel"),
                snip.get("customUrl", ""),
                snip.get("description", ""),
                snip.get("country", ""),
                snip.get("publishedAt", ""),
                snip.get("thumbnails", {}).get("high", {}).get("url", ""),
                branding.get("bannerExternalUrl", ""),
                int(stats.get("subscriberCount", 0)),
                int(stats.get("viewCount", 0)),
                int(stats.get("videoCount", 0)),
                json.dumps(ch, ensure_ascii=False),
                "",
            ),
        )

        # Fetch upload video IDs
        video_ids: list[str] = []
        if uploads_pl:
            next_page = None
            while len(video_ids) < max_videos:
                pl_resp = yt.playlistItems().list(
                    part="contentDetails",
                    playlistId=uploads_pl,
                    maxResults=min(50, max_videos - len(video_ids)),
                    pageToken=next_page,
                ).execute()
                for it in pl_resp.get("items", []):
                    vid = it.get("contentDetails", {}).get("videoId")
                    if vid:
                        video_ids.append(vid)
                next_page = pl_resp.get("nextPageToken")
                if not next_page:
                    break

        # Fetch video details in batches of 50
        analytics_warnings: list[str] = []
        per_video_analytics: dict[str, dict[str, Any]] = {}
        try:
            yta = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
            end_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            start_date = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%d")
            for offset in range(1, max(201, len(video_ids)+1), 200):
                rep = yta.reports().query(
                    ids="channel==MINE",
                    startDate=start_date,
                    endDate=end_date,
                    dimensions="video",
                    metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost",
                    maxResults=200, startIndex=offset,
                    sort="-views",
                ).execute()
                headers = [h["name"] for h in rep.get("columnHeaders", [])]
                for row in rep.get("rows", []):
                    rec = dict(zip(headers, row))
                    per_video_analytics[str(rec["video"])] = rec
                if len(rep.get("rows", [])) < 200 or all(vid in per_video_analytics for vid in video_ids):
                    break
        except HttpError as exc:
            analytics_warnings.append(f"YouTube Analytics API partial/unavailable ({exc.resp.status}): using Data API stats + Studio CSV fallback.")
        except Exception as exc:
            analytics_warnings.append(f"YouTube Analytics API skipped ({type(exc).__name__})")

        imported = 0
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            v_resp = yt.videos().list(part="snippet,contentDetails,statistics", id=",".join(batch)).execute()
            for v in v_resp.get("items", []):
                vid = v["id"]
                vsnip = v.get("snippet", {})
                vstats = v.get("statistics", {})
                dur = parse_iso8601_duration(v.get("contentDetails", {}).get("duration", ""))
                fmt = "short" if 0 < dur <= 61 else "long_form"
                an = per_video_analytics.get(vid, {})
                sources = {
                    "views": "youtube_data_api",
                    "analytics_views": an.get("views"),
                    "analytics_start": start_date if an else None,
                    "analytics_end": end_date if an else None,
                    "subscribers_gained": "youtube_analytics_api" if an else "unavailable",
                    "likes": "youtube_data_api",
                    "comments": "youtube_data_api",
                    "watch_time_minutes": "youtube_analytics_api" if an else "unavailable_requires_analytics_or_csv",
                    "impressions": "requires_studio_csv_export",
                    "ctr_percent": "requires_studio_csv_export",
                }
                self.db.execute(
                    """
                    INSERT INTO videos (
                        id, channel_id, title, description, published_at, duration_seconds, format,
                        category_id, tags_json, thumbnail_url, views, likes, comments,
                        watch_time_minutes, avg_view_duration_sec, avg_percentage_viewed,
                        subscribers_gained, subscribers_lost, metric_sources_json, is_demo, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        title=excluded.title, description=excluded.description, duration_seconds=excluded.duration_seconds,
                        format=excluded.format, tags_json=excluded.tags_json, thumbnail_url=excluded.thumbnail_url,
                        views=excluded.views, likes=excluded.likes, comments=excluded.comments,
                        watch_time_minutes=COALESCE(NULLIF(excluded.watch_time_minutes, 0), videos.watch_time_minutes),
                        avg_view_duration_sec=COALESCE(NULLIF(excluded.avg_view_duration_sec, 0), videos.avg_view_duration_sec),
                        avg_percentage_viewed=COALESCE(excluded.avg_percentage_viewed, videos.avg_percentage_viewed),
                        subscribers_gained=COALESCE(NULLIF(excluded.subscribers_gained, 0), videos.subscribers_gained),
                        subscribers_lost=COALESCE(NULLIF(excluded.subscribers_lost, 0), videos.subscribers_lost),
                        metric_sources_json=excluded.metric_sources_json, is_demo=0, updated_at=excluded.updated_at
                    """,
                    (
                        vid,
                        ch_id,
                        vsnip.get("title", "Untitled"),
                        vsnip.get("description", ""),
                        vsnip.get("publishedAt", ""),
                        dur,
                        fmt,
                        vsnip.get("categoryId", ""),
                        json.dumps(vsnip.get("tags", []), ensure_ascii=False),
                        vsnip.get("thumbnails", {}).get("high", {}).get("url", ""),
                        int(vstats.get("viewCount", 0)),
                        int(vstats.get("likeCount", 0)),
                        int(vstats.get("commentCount", 0)),
                        float(an.get("estimatedMinutesWatched", 0.0)),
                        float(an.get("averageViewDuration", 0.0)),
                        float(an["averageViewPercentage"]) if "averageViewPercentage" in an else None,
                        int(an.get("subscribersGained", 0)),
                        int(an.get("subscribersLost", 0)),
                        json.dumps(sources),
                        now,
                    ),
                )
                imported += 1
        self.db.execute("UPDATE channels SET last_synced_at=? WHERE id=?", (utc_now_iso(), ch_id))

        return {
            "channel_id": ch_id,
            "channel_title": snip.get("title", "My Channel"),
            "videos_imported": imported,
            "analytics_enriched": sum(vid in per_video_analytics for vid in video_ids),
            "warnings": analytics_warnings,
            "csv_recommended_for": ["impressions", "ctr_percent", "returning_viewers", "new_viewers"],
        }

    def import_studio_csv(self, csv_text: str, channel_id: str | None = None, channel_title: str = "Imported YouTube Channel") -> dict[str, Any]:
        """Imports official YouTube Studio CSV exports (Table data.csv) including Impressions & CTR."""
        reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")

        def norm_key(k: str) -> str:
            return re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_")

        now = utc_now_iso()
        headers = {norm_key(k) for k in reader.fieldnames}
        if not headers.intersection({"video_title", "title", "video"}) or "views" not in headers:
            raise ValueError("Expected Studio table data with Video title and Views columns")
        target_ch = channel_id
        if not target_ch:
            existing = self.db.fetch_one("SELECT id FROM channels WHERE is_demo = 0 AND id = ?", (self.db.get_setting("active_channel_id"),))
            if existing:
                target_ch = existing["id"]
            else:
                target_ch = "csv_channel_local"
                self.db.execute(
                    """
                    INSERT OR IGNORE INTO channels (
                        id, title, handle, description, is_demo, data_source, last_synced_at
                    ) VALUES (?, ?, '@imported', 'Channel data imported from YouTube Studio CSV.', 0, 'studio_csv', ?)
                    """,
                    (target_ch, channel_title, now),
                )

        imported = 0
        updated_ctr = 0
        total_views = 0
        total_subs = 0

        for idx, raw_row in enumerate(reader):
            row = {norm_key(k): (v or "").strip() for k, v in raw_row.items() if k}
            vid = row.get("content") or row.get("video_id") or row.get("id")
            title = row.get("video_title") or row.get("title") or row.get("video") or ""
            if not title or (vid or "").lower() == "total" or title.lower() == "total":
                continue

            if not vid:
                vid = "csv_" + hashlib.sha256(f"{target_ch}|{title}|{row.get('video_publish_time', '')}".encode()).hexdigest()[:24]
            owner = self.db.fetch_one("SELECT channel_id FROM videos WHERE id=?", (vid,))
            if owner and owner["channel_id"] != target_ch:
                raise ValueError("Video ID belongs to another channel. Check the CSV source.")

            def to_int(val: str | None) -> int:
                if not val or val in {"-", "--", "N/A"}:
                    return 0
                try:
                    return int(float(val.replace(",", "").replace("%", "")))
                except Exception:
                    return 0

            def to_opt_int(val: str | None) -> int | None:
                if not val or val in {"-", "--", "N/A"}:
                    return None
                try:
                    return int(float(val.replace(",", "")))
                except Exception:
                    return None

            def to_opt_float(val: str | None) -> float | None:
                if not val or val in {"-", "--", "N/A"}:
                    return None
                try:
                    return float(val.replace(",", "").replace("%", ""))
                except Exception:
                    return None

            def to_sec(val: str | None) -> float:
                if not val or val in {"-", "--"}:
                    return 0.0
                if ":" in val:
                    parts = [int(p) for p in val.split(":") if p.isdigit()]
                    if len(parts) == 3:
                        return float(parts[0] * 3600 + parts[1] * 60 + parts[2])
                    if len(parts) == 2:
                        return float(parts[0] * 60 + parts[1])
                return float(to_opt_float(val) or 0.0)

            views = to_int(row.get("views"))
            watch_hours = to_opt_float(row.get("watch_time_hours") or row.get("watch_time"))
            watch_min = (watch_hours * 60.0) if watch_hours is not None else float(to_opt_float(row.get("watch_time_minutes")) or 0.0)
            avg_dur = to_sec(row.get("average_view_duration") or row.get("avg_view_duration"))
            avg_pct = to_opt_float(row.get("average_percentage_viewed") or row.get("avg_percentage_viewed"))
            dur_sec = int(to_sec(row.get("duration") or row.get("video_duration")))
            subs = to_int(row.get("subscribers_gained"))
            likes = to_int(row.get("likes"))
            comments = to_int(row.get("comments") or row.get("comments_added"))
            impressions = to_opt_int(row.get("impressions"))
            ctr = to_opt_float(row.get("impressions_click_through_rate") or row.get("impressions_click_through_rate_") or row.get("ctr"))
            ret_viewers = to_opt_int(row.get("returning_viewers"))
            new_viewers = to_opt_int(row.get("new_viewers"))
            revenue = to_opt_float(row.get("your_estimated_revenue_usd") or row.get("estimated_revenue"))
            pub = row.get("video_publish_time") or row.get("published_at") or ""
            for pattern in ("%b %d, %Y", "%B %d, %Y"):
                try:
                    pub = datetime.strptime(pub, pattern).date().isoformat()
                    break
                except ValueError:
                    continue
            fmt = "short" if 0 < dur_sec <= 61 else ("long_form" if dur_sec else "unknown")

            sources = {
                "views": "studio_csv",
                "watch_time_minutes": "studio_csv" if watch_hours is not None or row.get("watch_time_minutes") else "unavailable",
                "subscribers_gained": "studio_csv" if row.get("subscribers_gained") else "unavailable",
                "impressions": "studio_csv" if impressions is not None else "unavailable",
                "ctr_percent": "studio_csv" if ctr is not None else "unavailable",
                "returning_viewers": "studio_csv" if ret_viewers is not None else "unavailable",
            }
            if ctr is not None:
                updated_ctr += 1

            self.db.execute(
                """
                INSERT INTO videos (
                    id, channel_id, title, published_at, duration_seconds, format,
                    views, likes, comments, watch_time_minutes, avg_view_duration_sec,
                    avg_percentage_viewed, subscribers_gained, impressions, ctr_percent,
                    returning_viewers, new_viewers, estimated_revenue, metric_sources_json, is_demo, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title, views=MAX(videos.views, excluded.views),
                    likes=MAX(videos.likes, excluded.likes), comments=MAX(videos.comments, excluded.comments),
                    watch_time_minutes=CASE WHEN excluded.watch_time_minutes > 0 THEN excluded.watch_time_minutes ELSE videos.watch_time_minutes END,
                    avg_view_duration_sec=CASE WHEN excluded.avg_view_duration_sec > 0 THEN excluded.avg_view_duration_sec ELSE videos.avg_view_duration_sec END,
                    avg_percentage_viewed=COALESCE(excluded.avg_percentage_viewed, videos.avg_percentage_viewed),
                    subscribers_gained=MAX(videos.subscribers_gained, excluded.subscribers_gained),
                    impressions=COALESCE(excluded.impressions, videos.impressions),
                    ctr_percent=COALESCE(excluded.ctr_percent, videos.ctr_percent),
                    returning_viewers=COALESCE(excluded.returning_viewers, videos.returning_viewers),
                    new_viewers=COALESCE(excluded.new_viewers, videos.new_viewers),
                    estimated_revenue=COALESCE(excluded.estimated_revenue, videos.estimated_revenue),
                    metric_sources_json=excluded.metric_sources_json, updated_at=excluded.updated_at
                """,
                (
                    vid, target_ch, title, pub, dur_sec, fmt,
                    views, likes, comments, watch_min, avg_dur,
                    avg_pct, subs, impressions, ctr,
                    ret_viewers, new_viewers, revenue, json.dumps(sources), now,
                ),
            )
            imported += 1
            total_views += views
            total_subs += subs

        if not imported:
            raise ValueError("No video rows found")
        # Update channel aggregates if csv_channel_local
        self.db.execute(
            """
            UPDATE channels
            SET video_count = (SELECT COUNT(*) FROM videos WHERE channel_id = ?),
                view_count = MAX(view_count, ?),

                last_synced_at = ?
            WHERE id = ?
            """,
            (target_ch, total_views, now, target_ch),
        )
        return {
            "channel_id": target_ch,
            "rows_imported": imported,
            "videos_with_ctr": updated_ctr,
            "data_source": "studio_csv",
        }

    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: list[str],
        category_id: str = "28",
        privacy_status: str = "private",
        scheduled_publish_at: str | None = None,
        thumbnail_path: str | None = None,
        expected_channel: str | None = None,
        synthetic: bool = False,
    ) -> dict[str, Any]:
        creds = self.get_credentials()
        if not creds:
            raise ValueError("YouTube OAuth connection required to upload videos.")
        if UPLOAD_SCOPE not in (creds.scopes or []):
            raise ValueError("Upload scope not granted. Reconnect OAuth with upload permission enabled in Settings.")

        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        if not expected_channel:
            raise ValueError("Choose a synchronized YouTube channel before publishing.")
        accounts = yt.channels().list(part="id", mine=True).execute().get("items", [])
        if len(accounts) != 1 or accounts[0]["id"] != expected_channel:
            raise ValueError("The connected channel differs from the approved project.")
        status_body: dict[str, Any] = {"privacyStatus": privacy_status, "containsSyntheticMedia": synthetic}
        if scheduled_publish_at:
            status_body["privacyStatus"] = "private"
            status_body["publishAt"] = scheduled_publish_at

        body = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags[:15],
                "categoryId": category_id,
            },
            "status": status_body,
        }
        media = MediaFileUpload(video_path, chunksize=4 * 1024 * 1024, resumable=True)
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()

        yt_vid = resp["id"]
        if thumbnail_path:
            try:
                yt.thumbnails().set(videoId=yt_vid, media_body=MediaFileUpload(thumbnail_path)).execute()
            except Exception:
                pass
        return {"youtube_video_id": yt_vid, "url": f"https://www.youtube.com/watch?v={yt_vid}"}
