"""Hardware detection, live resource monitoring, and performance profile selection."""
from __future__ import annotations

from functools import lru_cache
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

import psutil

from app.config import settings

PERFORMANCE_PROFILES: dict[str, dict[str, Any]] = {
    "lightweight": {
        "name": "Lightweight Mode",
        "description": "Minimal resource usage, smaller local models, CPU-safe rendering, lightweight overlays.",
        "recommended_llm": "qwen2.5:1.5b",
        "max_vram_mb": 2048,
        "ffmpeg_encoder": "libx264",
        "ffmpeg_preset": "veryfast",
        "ffmpeg_crf": 24,
        "resolution": "1280x720",
        "fps": 24,
        "max_cpu_threads": 4,
        "enable_ken_burns": False,
        "enable_local_image_gen": False,
    },
    "balanced": {
        "name": "Balanced Mode",
        "description": "Optimized for 4 GB VRAM laptops: 1080p production with NVENC (or fast x264 fallback) and 3B quantized LLM.",
        "recommended_llm": "qwen2.5:3b",
        "max_vram_mb": 3584,
        "ffmpeg_encoder": "auto",
        "ffmpeg_preset": "fast",
        "ffmpeg_crf": 21,
        "resolution": "1920x1080",
        "fps": 30,
        "max_cpu_threads": 6,
        "enable_ken_burns": True,
        "enable_local_image_gen": False,
    },
    "quality": {
        "name": "Quality Mode",
        "description": "Higher bitrate 1080p rendering and richer transitions while strictly enforcing 4 GB VRAM & RAM ceilings.",
        "recommended_llm": "qwen2.5:3b",
        "max_vram_mb": 3800,
        "ffmpeg_encoder": "auto",
        "ffmpeg_preset": "medium",
        "ffmpeg_crf": 18,
        "resolution": "1920x1080",
        "fps": 30,
        "max_cpu_threads": 8,
        "enable_ken_burns": True,
        "enable_local_image_gen": False,
    },
}


def find_ffmpeg_executable() -> str | None:
    system_ff = shutil.which("ffmpeg")
    if system_ff:
        return system_ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_ffprobe_executable() -> str | None:
    system_fp = shutil.which("ffprobe")
    if system_fp:
        return system_fp
    ff = find_ffmpeg_executable()
    if ff:
        candidate = Path(ff).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if candidate.exists():
            return str(candidate)
    return None


@lru_cache(maxsize=2)
def probe_nvenc(ff: str) -> bool:
    """An encoder listing alone cannot confirm driver compatibility."""
    result = subprocess.run([ff, "-v", "error", "-nostdin", "-f", "lavfi",
        "-i", "color=size=320x240:rate=24", "-frames:v", "1", "-c:v", "h264_nvenc",
        "-f", "null", "-"], capture_output=True, timeout=8)
    return result.returncode == 0


def detect_gpu() -> dict[str, Any]:
    info: dict[str, Any] = {
        "available": False,
        "vendor": "none",
        "name": "CPU Only",
        "driver_version": None,
        "vram_total_mb": 0,
        "vram_free_mb": 0,
        "vram_used_mb": 0,
        "utilization_pct": 0,
        "nvenc_supported": False,
    }
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            out = subprocess.check_output(
                [
                    nvidia_smi,
                    "--query-gpu=name,driver_version,memory.total,memory.free,memory.used,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=5,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out:
                parts = [p.strip() for p in out.splitlines()[0].split(",")]
                if len(parts) >= 6:
                    info.update(
                        {
                            "available": True,
                            "vendor": "NVIDIA",
                            "name": parts[0],
                            "driver_version": parts[1],
                            "vram_total_mb": int(float(parts[2])),
                            "vram_free_mb": int(float(parts[3])),
                            "vram_used_mb": int(float(parts[4])),
                            "utilization_pct": int(float(parts[5])),
                        }
                    )
        except Exception:
            pass

    ff = find_ffmpeg_executable()
    if info["available"] and ff:
        try:
            info["nvenc_supported"] = probe_nvenc(ff)
        except Exception:
            info["nvenc_supported"] = False
    return info


def detect_disks(target_path: Path | None = None) -> list[dict[str, Any]]:
    disks: list[dict[str, Any]] = []
    seen: set[str] = set()
    if os.name == "nt":
        for letter in "CDEFGHIJ":
            root = f"{letter}:\\"
            if os.path.exists(root):
                try:
                    u = shutil.disk_usage(root)
                    disks.append(
                        {
                            "mount": f"{letter}:",
                            "total_gb": round(u.total / (1024**3), 2),
                            "free_gb": round(u.free / (1024**3), 2),
                            "used_pct": round((u.used / u.total) * 100, 1) if u.total else 0.0,
                            "low_space_warning": (u.free / (1024**3)) < max(10.0, settings.min_free_disk_gb * 2),
                        }
                    )
                    seen.add(letter.upper())
                except Exception:
                    pass
    else:
        p = target_path or settings.projects_dir
        u = shutil.disk_usage(str(p))
        disks.append(
            {
                "mount": "/",
                "total_gb": round(u.total / (1024**3), 2),
                "free_gb": round(u.free / (1024**3), 2),
                "used_pct": round((u.used / u.total) * 100, 1) if u.total else 0.0,
                "low_space_warning": (u.free / (1024**3)) < 10.0,
            }
        )
    return disks


def get_target_disk_free_gb(path: Path | None = None) -> float:
    p = path or settings.projects_dir
    p.mkdir(parents=True, exist_ok=True)
    u = shutil.disk_usage(str(p))
    return round(u.free / (1024**3), 2)


def recommend_profile(ram_gb: float, vram_mb: int, logical_cores: int) -> str:
    if ram_gb < 12 or logical_cores < 4:
        return "lightweight"
    if vram_mb >= 3500 and ram_gb >= 16:
        return "balanced"
    if ram_gb >= 16 and logical_cores >= 8:
        return "balanced"
    return "lightweight"


def get_hardware_snapshot(active_profile: str | None = None, projects_dir: Path | None = None) -> dict[str, Any]:
    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=0.1)
    logical = os.cpu_count() or 4
    physical = psutil.cpu_count(logical=False) or max(2, logical // 2)
    ram_total_gb = round(vm.total / (1024**3), 2)
    ram_avail_gb = round(vm.available / (1024**3), 2)
    gpu = detect_gpu()
    ff = find_ffmpeg_executable()
    fp = find_ffprobe_executable()
    disks = detect_disks(projects_dir)
    target_path = projects_dir or settings.projects_dir
    target_free_gb = get_target_disk_free_gb(target_path)
    recommended = recommend_profile(ram_total_gb, gpu["vram_total_mb"], logical)

    chosen = active_profile or settings.performance_profile
    if chosen == "auto" or chosen not in PERFORMANCE_PROFILES:
        chosen = recommended

    # Recommend storage drive with most free space if current drive is low
    recommended_storage_drive = None
    if target_free_gb < 15.0 and disks:
        best = max(disks, key=lambda d: d["free_gb"])
        if best["free_gb"] > target_free_gb + 10.0:
            recommended_storage_drive = best["mount"]

    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python_version": platform.python_version(),
        "cpu": {
            "physical_cores": physical,
            "logical_cores": logical,
            "usage_pct": cpu_pct,
        },
        "ram": {
            "total_gb": ram_total_gb,
            "available_gb": ram_avail_gb,
            "used_pct": vm.percent,
        },
        "gpu": gpu,
        "ffmpeg": {
            "available": bool(ff),
            "path": ff,
            "ffprobe_available": bool(fp),
            "preferred_encoder": "h264_nvenc" if (gpu["nvenc_supported"] and chosen != "lightweight") else "libx264",
        },
        "ollama_installed": bool(shutil.which("ollama")),
        "piper_installed": bool(shutil.which("piper")),
        "disks": disks,
        "storage": {
            "projects_dir": str(target_path),
            "free_gb": target_free_gb,
            "min_free_gb": settings.min_free_disk_gb,
            "low_disk_alert": target_free_gb < max(10.0, settings.min_free_disk_gb * 2),
            "recommended_drive": recommended_storage_drive,
        },
        "recommended_profile": recommended,
        "active_profile": chosen,
        "profile_config": PERFORMANCE_PROFILES[chosen],
        "profiles": PERFORMANCE_PROFILES,
    }
