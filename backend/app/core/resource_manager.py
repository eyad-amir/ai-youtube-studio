"""Resource manager enforcing 4 GB VRAM ceiling, sequential AI execution, and disk guards."""
from __future__ import annotations

import gc
import shutil
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import httpx

from app.config import settings
from app.core.hardware import get_target_disk_free_gb


class DiskSpaceError(RuntimeError):
    pass


class ResourceManager:
    """Coordinates sequential execution of GPU/LLM/render heavy jobs and unloads models."""

    def __init__(self) -> None:
        self._heavy_lock = threading.Lock()
        self._active_task: str | None = None
        self._active_model: str | None = None

    @property
    def active_task(self) -> str | None:
        return self._active_task

    @property
    def active_model(self) -> str | None:
        return self._active_model

    def check_disk_space(self, target_dir: Path | None = None, required_gb: float | None = None) -> float:
        threshold = required_gb if required_gb is not None else settings.min_free_disk_gb
        free_gb = get_target_disk_free_gb(target_dir or settings.projects_dir)
        if free_gb < threshold:
            raise DiskSpaceError(
                f"Insufficient disk space at {target_dir or settings.projects_dir}: "
                f"{free_gb:.2f} GB free, minimum required is {threshold:.2f} GB. "
                "Free disk space or change Projects Directory in Settings -> Storage."
            )
        return free_gb

    @contextmanager
    def acquire_heavy_slot(self, task_name: str, model_name: str | None = None) -> Iterator[None]:
        """Ensures only one VRAM/CPU-heavy workload runs at a time."""
        self._heavy_lock.acquire()
        self._active_task = task_name
        self._active_model = model_name
        try:
            yield
        finally:
            if model_name:
                self.unload_ollama_model(model_name)
            self._active_task = None
            self._active_model = None
            gc.collect()
            self._heavy_lock.release()

    def unload_ollama_model(self, model_name: str, base_url: str | None = None) -> bool:
        """Requests Ollama to immediately release VRAM (`keep_alive: 0`)."""
        url = (base_url or settings.ollama_base_url).rstrip("/") + "/api/generate"
        try:
            with httpx.Client(timeout=3.0) as client:
                client.post(url, json={"model": model_name, "keep_alive": 0, "prompt": ""})
            return True
        except Exception:
            return False

    def cleanup_temp_cache(self, max_age_hours: int = 48) -> dict[str, int | float]:
        import time

        cache_dir = settings.data_dir / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - max_age_hours * 3600
        removed = 0
        freed_bytes = 0
        for p in cache_dir.rglob("*"):
            if p.is_file() and p.stat().st_mtime < cutoff:
                try:
                    sz = p.stat().st_size
                    p.unlink()
                    removed += 1
                    freed_bytes += sz
                except Exception:
                    pass
        return {"files_removed": removed, "freed_mb": round(freed_bytes / (1024**2), 2)}


resource_manager = ResourceManager()
