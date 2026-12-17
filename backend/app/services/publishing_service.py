"""Publishing Manager with strict explicit approval gate and QA enforcement."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


from app.core.security import sha256_file
from app.database import Database, utc_now_iso
from app.providers.youtube import YouTubeProvider
from app.services.production_service import ProductionService


class PublishingService:
    def __init__(self, database: Database):
        self.db = database
        self.production = ProductionService(database)
        self.youtube = YouTubeProvider(database)

    def prepare_package(
        self,
        project_id: str,
        privacy_status: str = "private",
        scheduled_publish_at: str | None = None,
        category_id: str = "28",
    ) -> dict[str, Any]:
        proj = self.production.get_project(project_id)
        qa = proj.get("qa_report") or {}
        if privacy_status not in {"private", "unlisted", "public"}:
            raise ValueError("Invalid visibility")
        qa_passed = bool(qa.get("passed", False)) and proj["stage"] == "qa_complete"
        seo = proj.get("seo_metadata") or {}
        title = seo.get("recommended_title") or proj["title"]
        description = seo.get("description") or f"{proj['title']}\n\nGenerated with AI YouTube Studio."
        tags = seo.get("tags") or [proj["category"]]
        now = utc_now_iso()

        self.db.execute(
            """
            INSERT INTO publish_packages (
                project_id, channel_id, title, description, tags_json, category_id,
                privacy_status, scheduled_publish_at, synthetic_content_disclosure,
                approval_status, qa_passed, upload_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_approval', ?, 'not_uploaded', ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                title=excluded.title, description=excluded.description, tags_json=excluded.tags_json,
                privacy_status=excluded.privacy_status, scheduled_publish_at=excluded.scheduled_publish_at,
                synthetic_content_disclosure=excluded.synthetic_content_disclosure,
                category_id=excluded.category_id, approval_status='pending_approval',
                approved_at=NULL, approved_by=NULL, qa_passed=excluded.qa_passed, updated_at=excluded.updated_at
            """,
            (
                project_id, proj.get("channel_id"), title, description,
                json.dumps(tags, ensure_ascii=False), category_id, privacy_status,
                scheduled_publish_at, 1 if proj.get("synthetic_disclosure") else 0,
                1 if qa_passed else 0, now, now,
            ),
        )
        return self.get_package(project_id)

    def get_package(self, project_id: str) -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM publish_packages WHERE project_id = ?", (project_id,))
        if not row:
            raise ValueError(f"Publishing package not found for project: {project_id}")
        row["tags"] = json.loads(row.get("tags_json") or "[]")
        row["qa_passed"] = bool(row["qa_passed"])
        row["synthetic_content_disclosure"] = bool(row["synthetic_content_disclosure"])
        return row

    def approve_package(self, project_id: str, approved_by: str = "channel_owner") -> dict[str, Any]:
        pkg = self.get_package(project_id)
        if not pkg["qa_passed"]:
            raise ValueError("Cannot approve publishing: Automated QA has unresolved blockers. Fix issues and re-run QA first.")
        self.db.execute(
            "UPDATE publish_packages SET approval_status = 'approved', approved_at = ?, approved_by = ?, updated_at = ? WHERE project_id = ?",
            (utc_now_iso(), approved_by, utc_now_iso(), project_id),
        )
        return self.get_package(project_id)

    def revoke_approval(self, project_id: str) -> dict[str, Any]:
        self.db.execute(
            "UPDATE publish_packages SET approval_status = 'pending_approval', approved_at = NULL, updated_at = ? WHERE project_id = ?",
            (utc_now_iso(), project_id),
        )
        return self.get_package(project_id)

    def publish_to_youtube(self, project_id: str) -> dict[str, Any]:
        pkg = self.get_package(project_id)
        if pkg["upload_status"] != "not_uploaded":
            raise ValueError("Upload already attempted. Reconcile with YouTube before retrying.")

        if not pkg["qa_passed"]:
            raise ValueError("Publishing blocked: QA checks did not pass.")
        if pkg["approval_status"] != "approved":
            raise ValueError("Publishing blocked: Explicit user approval is required before uploading to YouTube.")

        proj = self.production.get_project(project_id)
        video_path = proj.get("output_video_path")
        if not video_path or not Path(video_path).exists():
            raise ValueError("Rendered video file does not exist.")

        if sha256_file(Path(video_path)) != proj["qa_report"].get("video_sha256"):
            raise ValueError("Video changed or missing checksum. Run QA again.")
        if not proj["qa_report"].get("passed") or proj["updated_at"] > pkg["approved_at"]:
            raise ValueError("Project changed. Repeat QA and approval.")
        if not pkg["channel_id"] or not self.db.fetch_one("SELECT 1 FROM channels WHERE id=? AND is_demo=0 AND data_source='youtube_api'", (pkg["channel_id"],)):
            raise ValueError("Only projects linked to a synchronized YouTube channel can upload.")
        if not self.youtube.get_oauth_status().get("upload_scope_granted"):
            raise ValueError("Reconnect YouTube with upload access.")
        with self.db.session() as conn:
            changed = conn.execute(
                """UPDATE publish_packages SET upload_status='uploading'
                   WHERE project_id=? AND upload_status='not_uploaded'
                   AND approval_status='approved' AND updated_at=?""",
                (project_id, pkg["updated_at"]),
            )
            if changed.rowcount != 1:
                raise ValueError("Package changed or already claimed")
        thumb_path = None
        for t in proj.get("thumbnails", []):
            if t.get("is_selected") and Path(t["file_path"]).exists():
                thumb_path = t["file_path"]
                break

        try:
            res = self.youtube.upload_video(
                video_path=video_path,
                title=pkg["title"],
                description=pkg["description"],
                tags=pkg["tags"],
                category_id=pkg["category_id"],
                privacy_status=pkg["privacy_status"],
                scheduled_publish_at=pkg.get("scheduled_publish_at"),
                thumbnail_path=thumb_path,
                expected_channel=pkg["channel_id"],
                synthetic=pkg["synthetic_content_disclosure"],
            )
            self.db.execute(
                "UPDATE publish_packages SET youtube_video_id = ?, upload_status = 'uploaded', upload_error = '', updated_at = ? WHERE project_id = ?",
                (res["youtube_video_id"], utc_now_iso(), project_id),
            )
            self.db.execute("UPDATE projects SET status = 'published', updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))
            return {**self.get_package(project_id), "youtube_url": res["url"]}
        except Exception as exc:
            self.db.execute(
                "UPDATE publish_packages SET upload_status = 'failed', upload_error = ?, updated_at = ? WHERE project_id = ?",
                (type(exc).__name__, utc_now_iso(), project_id),
            )
            raise
