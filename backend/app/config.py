"""Application configuration and path management."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


@dataclass
class Settings:
    host: str = os.getenv("AIYT_HOST", "127.0.0.1")
    port: int = int(os.getenv("AIYT_PORT", "8765"))
    data_dir: Path = (BASE_DIR / os.getenv("AIYT_DATA_DIR", str(BASE_DIR / "data"))).resolve()
    projects_dir: Path = (BASE_DIR / os.getenv("AIYT_PROJECTS_DIR", str(BASE_DIR / "data" / "projects"))).resolve()
    assets_dir: Path = (BASE_DIR / os.getenv("AIYT_ASSETS_DIR", str(BASE_DIR / "data" / "assets"))).resolve()
    secrets_dir: Path = (BASE_DIR / os.getenv("AIYT_DATA_DIR", str(BASE_DIR / "data"))).resolve() / "secrets"
    db_path: Path = (BASE_DIR / os.getenv("AIYT_DATA_DIR", str(BASE_DIR / "data"))).resolve() / "studio.db"
    zero_cost_mode: bool = os.getenv("AIYT_ZERO_COST_MODE", "true").lower() == "true"
    performance_profile: str = os.getenv("AIYT_PERFORMANCE_PROFILE", "auto")
    max_cpu_threads: int = int(os.getenv("AIYT_MAX_CPU_THREADS", "6"))
    min_free_disk_gb: float = float(os.getenv("AIYT_MIN_FREE_DISK_GB", "2.0"))
    ollama_base_url: str = os.getenv("AIYT_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("AIYT_OLLAMA_MODEL", "qwen2.5:3b")
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI",
        f"http://{os.getenv('AIYT_HOST', '127.0.0.1')}:{os.getenv('AIYT_PORT', '8765')}/api/channel/oauth/callback",
    )
    automation_mode: str = os.getenv("AIYT_AUTOMATION_MODE", "semi_automatic")
    require_publish_approval: bool = os.getenv("AIYT_REQUIRE_PUBLISH_APPROVAL", "true").lower() == "true"
    max_daily_videos: int = int(os.getenv("AIYT_MAX_DAILY_VIDEOS", "2"))

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.projects_dir, self.assets_dir, self.secrets_dir, self.data_dir / "backups", self.data_dir / "cache"):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
