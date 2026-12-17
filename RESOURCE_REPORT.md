# AI YouTube Studio — Hardware Compatibility & Resource Report

## 1. Verified Host Environment (Inspected 2026-12-17)

| Resource | Measured Value | Notes & Impact |
|---|---|---|
| **OS** | Windows 11 (`10.0.26300`) | Native Windows execution — no Docker required |
| **CPU** | 12 logical processors (Intel Core i7-10850H, 6C/12T) | Strong CPU for FFmpeg x264, Pandas/Scikit-learn, FastAPI |
| **RAM** | 31.78 GB total / ~13.55 GB free at inspection (57% used) | Comfortable for modular monolith + single local quantized LLM |
| **GPU** | NVIDIA Quadro T2000 with Max-Q Design | Driver `597.16` |
| **VRAM** | 4096 MiB total / 3935 MiB free | **Hard ceiling: <= 4 GB VRAM.** Strictly sequential AI tasks; max 3B Q4 quantized local LLM |
| **PyTorch** | `2.15.0+cpu` (CUDA not enabled in system PyTorch) | No CUDA PyTorch needed for core studio; FFmpeg NVENC uses NVIDIA driver directly |
| **Disk `C:`** | 242.79 GB total / **6.39 GB free** → **6.13 GB free after full build** | **CRITICAL WARNING**: Full build used only `0.26 GB` on `C:`, but project storage should be pointed to `E:` or `D:` |
| **Disk `D:`** | 221.62 GB total / 34.41 GB free | Good secondary storage option |
| **Disk `E:`** | 465.76 GB total / **296.24 GB free** | **Recommended** location for rendered videos, assets, and Ollama models |
| **Python** | `3.13.15` (`C:\Program Files\Python313\python.exe`) | Lightweight `.venv` using `--system-site-packages` |
| **Node.js / npm** | `v26.14.0` / `11.21.3` | Built production React SPA cleanly |
| **FFmpeg** | Bundled via `imageio-ffmpeg 0.8.2` (`h264_nvenc` + `libx264`) | Auto-detects system `ffmpeg` if installed later |
| **Ollama** | Not currently installed | Optional local LLM; app runs via deterministic local engine & activates Ollama automatically once installed |

## 2. Recommended Performance Profile

- **Auto-Selected Profile**: `Balanced Mode`
  - Resolution: `1920x1080` (Horizontal) / `1080x1920` (Shorts) @ 30 FPS
  - Encoder: `h264_nvenc` with automatic CPU `libx264 -preset fast -threads 6` fallback
  - Local LLM ceiling: `qwen2.5:3b` (~2.0 GB Q4_K_M), auto-unloaded (`keep_alive: 0`) after every call
  - Concurrent heavy tasks: Strictly `1` (`ResourceManager` semaphore)
  - Disk Guard: Blocks renders if target drive falls below `2.0 GB` free.

## 3. Measured Runtime Benchmark (1080p End-to-End Video Showcase)

| Metric | Measured Value |
|---|---|
| End-to-End Production Time (Research → Script → Scenes → Audio → SRT → 1080p MP4 → Thumbnails → QA) | **33.76 seconds** |
| Output File Size (`proj_52301da27b/final_video.mp4`) | **5.48 MB** |
| System RAM Usage During/After Render | **56.0%** (no memory bloat) |
| Extra VRAM Used (CPU `libx264` fallback) | **0 MiB** |
| Total Application Disk Footprint on `C:` (venv + node_modules + dist + demo render) | **~0.26 GB** |
| Automated QA Score | **100.0% (PASSED)** |
