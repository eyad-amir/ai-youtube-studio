"""Centralized Visual & Audio Asset Library with SHA-256 deduplication and license tracking."""
from __future__ import annotations

import json
import mimetypes
import shutil
import uuid
from pathlib import Path
from typing import Any

from PIL import Image

from app.config import settings
from app.core.security import sha256_file, validate_safe_filename
from app.database import Database, utc_now_iso

VALID_ASSET_TYPES = {
    "gameplay",
    "footage",
    "image",
    "music",
    "sfx",
    "branding",
    "chart",
    "icon",
    "voiceover",
}

SAFE_LICENSES = {
    "user_owned",
    "public_domain",
    "cc0",
    "cc_by",
    "royalty_free_verified",
    "generated_local",
}


class AssetService:
    def __init__(self, database: Database):
        self.db = database

    def get_assets_dir(self) -> Path:
        configured = self.db.get_setting("assets_dir")
        d = Path(configured) if configured else settings.assets_dir
        d.mkdir(parents=True, exist_ok=True)
        return d

    def list_assets(
        self,
        asset_type: str | None = None,
        category: str | None = None,
        search: str | None = None,
        collection_name: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["1=1"]
        params: list[Any] = []
        if asset_type and asset_type != "all":
            clauses.append("asset_type = ?")
            params.append(asset_type)
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if collection_name and collection_name != "all":
            clauses.append("collection_name = ?")
            params.append(collection_name)
        if search:
            clauses.append("(LOWER(name) LIKE ? OR LOWER(tags_json) LIKE ? OR LOWER(category) LIKE ?)")
            q = f"%{search.lower()}%"
            params.extend([q, q, q])

        rows = self.db.fetch_all(
            f"SELECT * FROM assets WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
            tuple(params),
        )
        for r in rows:
            r["tags"] = json.loads(r.get("tags_json") or "[]")
            r["license_verified"] = bool(r["license_verified"])
            r["exists"] = Path(r["file_path"]).exists()
            r["copyright_risk"] = r["license_type"] not in SAFE_LICENSES or not r["license_verified"]
        return rows

    def register_file(
        self,
        src_path: Path,
        original_filename: str,
        asset_type: str = "image",
        category: str = "general",
        tags: list[str] | None = None,
        collection_name: str = "default",
        license_type: str = "unknown",
        source_url: str = "",
        attribution: str = "",
    ) -> dict[str, Any]:
        safe_name = validate_safe_filename(original_filename)
        if asset_type not in VALID_ASSET_TYPES:
            asset_type = "image"

        ext = Path(safe_name).suffix.lower()
        if ext in {".png", ".jpg", ".jpeg", ".webp"}:
            with Image.open(src_path) as image:
                if image.width * image.height > 40_000_000 or image.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValueError("Unsupported image or excessive dimensions")
                image.verify()
        elif ext not in {".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".ogg", ".m4a"}:
            raise ValueError("Expected image, video or audio")
        else:
            import subprocess
            from app.core.hardware import find_ffmpeg_executable
            ff = find_ffmpeg_executable()
            if not ff:
                raise ValueError("FFmpeg required for media validation")
            stream = "0:a:0" if ext in {".wav", ".mp3", ".ogg", ".m4a"} else "0:v:0"
            result = subprocess.run([ff, "-nostdin", "-v", "error", "-xerror",
                "-protocol_whitelist", "file,pipe", "-format_whitelist",
                "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,mp3,wav,ogg",
                "-i", str(src_path), "-map", stream, "-t", "0.25", "-f", "null", "-"],
                capture_output=True,timeout=15)
            if result.returncode:
                raise ValueError("Unreadable media or unsupported stream")
        digest = sha256_file(src_path)
        existing = self.db.fetch_one("SELECT * FROM assets WHERE sha256 = ?", (digest,))
        if existing and Path(existing["file_path"]).exists():
            existing["tags"] = json.loads(existing.get("tags_json") or "[]")
            existing["duplicate_detected"] = True
            return existing

        asset_id = f"ast_{uuid.uuid4().hex[:12]}"
        dest_dir = self.get_assets_dir() / asset_type
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / f"{asset_id}_{safe_name}"
        shutil.copy2(src_path, dest_path)

        width = height = None
        mime, _ = mimetypes.guess_type(str(dest_path))
        if dest_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            try:
                with Image.open(dest_path) as im:
                    width, height = im.size
            except Exception:
                pass

        lic_verified = 1 if license_type in SAFE_LICENSES else 0
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO assets (
                id, name, asset_type, category, file_path, sha256, file_size_bytes,
                mime_type, width, height, tags_json, collection_name, license_type,
                source_url, attribution, license_verified, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                asset_id,
                safe_name,
                asset_type,
                category,
                str(dest_path),
                digest,
                dest_path.stat().st_size,
                mime or "application/octet-stream",
                width,
                height,
                json.dumps(tags or [], ensure_ascii=False),
                collection_name,
                license_type,
                source_url,
                attribution,
                lic_verified,
                now,
            ),
        )
        row = self.db.fetch_one("SELECT * FROM assets WHERE id = ?", (asset_id,))
        assert row is not None
        row["tags"] = tags or []
        row["license_verified"] = bool(lic_verified)
        row["duplicate_detected"] = False
        return row

    def delete_asset(self, asset_id: str, remove_file: bool = True) -> bool:
        row = self.db.fetch_one("SELECT file_path FROM assets WHERE id = ?", (asset_id,))
        if not row:
            return False
        if remove_file:
            p = Path(row["file_path"])
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass
        self.db.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        return True

    def match_asset_for_scene(self, scene_text: str, category: str = "") -> dict[str, Any] | None:
        """Matches a verified, license-safe visual asset to a scene by tags/category overlap."""
        candidates = self.db.fetch_all(
            "SELECT * FROM assets WHERE asset_type IN ('image', 'footage', 'gameplay', 'chart') AND license_verified = 1"
        )
        if not candidates:
            return None
        tokens = set(f"{scene_text} {category}".lower().split())
        best: tuple[int, dict[str, Any]] | None = None
        for c in candidates:
            if not Path(c["file_path"]).exists():
                continue
            tags = json.loads(c.get("tags_json") or "[]")
            blob = f"{c['name']} {c['category']} {' '.join(tags)}".lower()
            score = sum(1 for t in tokens if len(t) > 2 and t in blob)
            if score > 0 and (best is None or score > best[0]):
                best = (score, c)
        return best[1] if best else None
