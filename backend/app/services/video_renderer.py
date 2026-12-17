"""FFmpeg + Pillow + Matplotlib Video Production & Motion Graphics Renderer (NVENC / x264)."""
from __future__ import annotations

import json
import math
import os
import subprocess
import textwrap
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

from app.core.hardware import find_ffmpeg_executable
from app.core.resource_manager import resource_manager

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_ARABIC_SHAPING = True
except Exception:
    HAS_ARABIC_SHAPING = False


def has_arabic_chars(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06FF" for ch in text)


def shape_text(text: str) -> str:
    """Reshapes Arabic text for correct RTL ligatures in Pillow / Matplotlib."""
    if not text or not has_arabic_chars(text) or not HAS_ARABIC_SHAPING:
        return text
    try:
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except Exception:
        return text


def find_font_path(bold: bool = True, arabic: bool = False) -> str | None:
    win_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = []
    if arabic:
        candidates = [
            win_fonts / ("tahomabd.ttf" if bold else "tahoma.ttf"),
            win_fonts / ("arialbd.ttf" if bold else "arial.ttf"),
            win_fonts / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        ]
    else:
        candidates = [
            win_fonts / ("segoeuib.ttf" if bold else "segoeui.ttf"),
            win_fonts / ("arialbd.ttf" if bold else "arial.ttf"),
            win_fonts / ("tahomabd.ttf" if bold else "tahoma.ttf"),
        ]
    for p in candidates:
        if p.exists():
            return str(p)
    return None


def load_font(size: int, bold: bool = True, arabic: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fp = find_font_path(bold=bold, arabic=arabic)
    if fp:
        try:
            return ImageFont.truetype(fp, size)
        except Exception:
            pass
    return ImageFont.load_default()


PALETTES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    "gpu_tech_comparison": ((11, 17, 32), (17, 37, 68), (56, 189, 248)),
    "gaming_character_story": ((20, 11, 24), (48, 17, 38), (245, 158, 11)),
    "youtube_shorts": ((15, 15, 28), (34, 21, 66), (244, 63, 94)),
    "educational_documentary": ((12, 23, 28), (20, 48, 56), (45, 212, 191)),
    "tech_news": ((17, 24, 39), (30, 41, 59), (99, 102, 241)),
    "ranking_comparison": ((24, 18, 11), (54, 36, 15), (251, 191, 36)),
}


def _draw_vertical_gradient(w: int, h: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (w, h), top)
    draw = ImageDraw.Draw(base)
    for y in range(h):
        ratio = y / max(1, h - 1)
        r = int(top[0] + (bottom[0] - top[0]) * ratio)
        g = int(top[1] + (bottom[1] - top[1]) * ratio)
        b = int(top[2] + (bottom[2] - top[2]) * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return base


def _render_chart_image(chart_spec: dict[str, Any], out_path: Path, width: int, height: int, accent: tuple[int, int, int]) -> Path:
    """Renders crisp high-DPI data charts (bar comparisons, timelines, specs) via Matplotlib."""
    labels = [shape_text(str(x)) for x in chart_spec.get("labels", ["Option A", "Option B", "Option C"])]
    values = [float(x) for x in chart_spec.get("values", [72, 88, 64])]
    title = shape_text(str(chart_spec.get("title", "Data Comparison")))
    unit = str(chart_spec.get("unit", ""))

    dpi = 100
    fig, ax = plt.subplots(figsize=(width / dpi, height / dpi), dpi=dpi)
    fig.patch.set_facecolor("#0B1120")
    ax.set_facecolor("#111C33")

    accent_hex = "#{:02x}{:02x}{:02x}".format(*accent)
    bar_colors = [accent_hex if i == values.index(max(values)) else "#475569" for i in range(len(values))]
    bars = ax.barh(labels, values, color=bar_colors, height=0.52, edgecolor="#E2E8F0", linewidth=0.8)
    ax.invert_yaxis()
    ax.set_title(title, color="#F8FAFC", fontsize=22, fontweight="bold", pad=18)
    ax.tick_params(colors="#CBD5E1", labelsize=14)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color("#334155")
    ax.grid(axis="x", color="#1E293B", linestyle="--", alpha=0.8)

    max_v = max(values) if values else 1.0
    ax.set_xlim(0, max_v * 1.22)
    for bar, val in zip(bars, values):
        ax.text(
            val + max_v * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{val:g} {unit}".strip(),
            va="center",
            color="#F8FAFC",
            fontsize=15,
            fontweight="bold",
        )

    plt.tight_layout(pad=2.2)
    fig.savefig(str(out_path), dpi=dpi, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_path


def render_scene_frame_image(
    scene: dict[str, Any],
    out_png: Path,
    width: int,
    height: int,
    template: str,
    scene_index: int,
    total_scenes: int,
    channel_name: str = "AI YouTube Studio",
    asset_path: Path | None = None,
) -> Path:
    """Composes a broadcast-clean 1080p/vertical motion-graphic frame (with chart or B-roll support)."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    top_c, bot_c, accent = PALETTES.get(template, PALETTES["educational_documentary"])
    is_vertical = height > width

    chart_spec = scene.get("chart_spec") or {}
    if isinstance(chart_spec, str):
        try:
            chart_spec = json.loads(chart_spec)
        except Exception:
            chart_spec = {}

    # Background layer: matched asset image OR chart OR editorial gradient
    if scene.get("visual_type") == "chart" and chart_spec.get("labels"):
        _render_chart_image(chart_spec, out_png, width, height, accent)
        img = Image.open(out_png).convert("RGB")
    elif asset_path and asset_path.exists() and asset_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
        src = Image.open(asset_path).convert("RGB")
        # Cover crop to exact dimensions
        src_ratio = src.width / max(1, src.height)
        dst_ratio = width / max(1, height)
        if src_ratio > dst_ratio:
            new_h = height
            new_w = int(height * src_ratio)
        else:
            new_w = width
            new_h = int(width / src_ratio)
        src = src.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - width) // 2
        top = (new_h - height) // 2
        img = src.crop((left, top, left + width, top + height))
        # Dark readable gradient scrim
        scrim = Image.new("RGBA", (width, height), (8, 12, 22, 135))
        img = Image.alpha_composite(img.convert("RGBA"), scrim).convert("RGB")
    else:
        img = _draw_vertical_gradient(width, height, top_c, bot_c)

    draw = ImageDraw.Draw(img)

    # Subtle geometric accent grid & frame accents
    margin = int(width * 0.06)
    draw.rectangle([margin, margin, margin + 10, margin + 90], fill=accent)
    # Top progress bar showing narrative pacing
    prog_w = int((width - 2 * margin) * ((scene_index + 1) / max(1, total_scenes)))
    draw.rectangle([margin, int(height * 0.03), width - margin, int(height * 0.03) + 6], fill=(51, 65, 85))
    draw.rectangle([margin, int(height * 0.03), margin + prog_w, int(height * 0.03) + 6], fill=accent)

    # Scene badge + channel watermark
    badge_font = load_font(26 if not is_vertical else 30, bold=True, arabic=has_arabic_chars(channel_name))
    badge_text = f"SCENE {scene_index + 1}/{total_scenes}  •  {shape_text(channel_name[:28])}"
    draw.text((margin + 24, margin + 4), badge_text, fill=accent, font=badge_font)

    # Heading
    heading_raw = str(scene.get("heading") or f"Section {scene_index + 1}")
    is_ar = has_arabic_chars(heading_raw) or has_arabic_chars(str(scene.get("on_screen_text", "")))
    head_size = 56 if not is_vertical else 58
    head_font = load_font(head_size, bold=True, arabic=is_ar)
    wrap_w = 24 if is_vertical else 34
    head_lines = textwrap.wrap(heading_raw, width=wrap_w)[:3]
    y_cursor = margin + 46
    for ln in head_lines:
        shaped = shape_text(ln)
        draw.text((margin + 24, y_cursor), shaped, fill=(248, 250, 252), font=head_font)
        y_cursor += head_size + 14

    # Primary on-screen visual focus card (if not a full-bleed chart)
    body_raw = str(scene.get("on_screen_text") or scene.get("narration") or "")[:240]
    if scene.get("visual_type") != "chart" and body_raw:
        card_top = max(y_cursor + 30, int(height * 0.34))
        card_bot = int(height * 0.78)
        draw.rounded_rectangle(
            [margin, card_top, width - margin, card_bot],
            radius=22,
            fill=(15, 23, 42),
            outline=accent,
            width=3,
        )
        body_size = 38 if not is_vertical else 42
        body_font = load_font(body_size, bold=False, arabic=has_arabic_chars(body_raw))
        body_lines = textwrap.wrap(body_raw, width=28 if is_vertical else 44)[:6]
        by = card_top + 42
        for bl in body_lines:
            draw.text((margin + 42, by), shape_text(bl), fill=(226, 232, 240), font=body_font)
            by += body_size + 16

    # Safe-area footer indicator
    foot_font = load_font(22, bold=False)
    tone = str(scene.get("emotional_tone", "informative")).upper()
    cam = str(scene.get("camera_motion", "zoom_in")).replace("_", " ").upper()
    draw.text((margin, height - margin - 24), f"{tone}  |  {cam}", fill=(148, 163, 184), font=foot_font)

    img.save(str(out_png), "PNG")
    return out_png


def _ffmpeg_encode_args(encoder: str, preset: str, crf: int, threads: int) -> list[str]:
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-threads", str(threads), "-pix_fmt", "yuv420p"]


def render_scene_clip(
    image_path: Path,
    out_mp4: Path,
    duration_sec: float,
    width: int,
    height: int,
    fps: int = 30,
    camera_motion: str = "zoom_in",
    encoder: str = "auto",
    preset: str = "fast",
    crf: int = 21,
    threads: int = 6,
    enable_ken_burns: bool = True,
) -> dict[str, Any]:
    """Renders an individual animated scene clip using FFmpeg with NVENC->libx264 fallback."""
    ff = find_ffmpeg_executable()
    if not ff:
        raise RuntimeError("FFmpeg binary not found.")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.5, float(duration_sec))
    frames = max(int(dur * fps), fps)

    use_zoompan = enable_ken_burns and camera_motion != "static"
    if use_zoompan:
        if camera_motion == "zoom_out":
            zp = f"scale={int(width*1.12)}:{int(height*1.12)},zoompan=z='max(1.0,1.12-0.0007*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif camera_motion == "pan_right":
            zp = f"scale={int(width*1.15)}:{int(height*1.15)},zoompan=z='1.08':x='min(iw-iw/zoom,on*0.6)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        else:
            zp = f"scale={int(width*1.12)}:{int(height*1.12)},zoompan=z='min(1.12,1.0+0.0006*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        vf = f"{zp},fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.5, dur - 0.35):.2f}:d=0.35"
    else:
        vf = f"scale={width}:{height},fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.5, dur - 0.35):.2f}:d=0.35"

    encoders_to_try = ["h264_nvenc", "libx264"] if encoder in ("auto", "h264_nvenc") else ["libx264"]
    last_err = ""
    for enc in encoders_to_try:
        input_args = ["-i", str(image_path)] if use_zoompan else ["-loop", "1", "-t", f"{dur:.2f}", "-i", str(image_path)]
        cmd = [
            ff, "-y",
            *input_args,
            "-vf", vf,
            "-t", f"{dur:.2f}",
            "-r", str(fps),
            *_ffmpeg_encode_args(enc, preset, crf, threads),
            "-an",
            str(out_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 1000:
            return {"clip_path": str(out_mp4), "encoder_used": enc, "duration_sec": dur}
        last_err = res.stderr[-500:]
    raise RuntimeError(f"FFmpeg scene render failed: {last_err}")


def assemble_final_video(
    clip_paths: list[Path],
    voice_audio_path: Path,
    out_mp4: Path,
    subtitle_srt: Path | None = None,
    bg_music_path: Path | None = None,
    encoder: str = "auto",
    preset: str = "fast",
    crf: int = 21,
    threads: int = 6,
) -> dict[str, Any]:
    """Concatenates rendered scenes, mixes voiceover + ducked music, and exports final MP4."""
    ff = find_ffmpeg_executable()
    if not ff:
        raise RuntimeError("FFmpeg executable not found.")
    if not clip_paths:
        raise ValueError("No scene clips supplied to assemble.")

    resource_manager.check_disk_space(out_mp4.parent)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    concat_list = out_mp4.parent / "concat_list.txt"
    lines = [f"file '{p.resolve().as_posix()}'" for p in clip_paths]
    concat_list.write_text("\n".join(lines), encoding="utf-8")

    # Step 1: Concatenate video clips smoothly
    concat_video = out_mp4.parent / "video_only.mp4"
    subprocess.run(
        [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(concat_video)],
        check=True,
        capture_output=True,
        text=True,
        timeout=180,
    )

    # Step 2: Mux voiceover (+ optional ducked background music) & optional soft subtitle track
    with resource_manager.acquire_heavy_slot("ffmpeg:final_mux"):
        cmd = [ff, "-y", "-i", str(concat_video), "-i", str(voice_audio_path)]
        filter_complex = None
        map_args = ["-map", "0:v:0", "-map", "1:a:0"]

        if bg_music_path and bg_music_path.exists():
            cmd += ["-stream_loop", "-1", "-i", str(bg_music_path)]
            # Duck background music under narration using sidechaincompress
            filter_complex = (
                "[2:a]volume=0.18[bgm];"
                "[1:a]asplit=2[voice_sc][voice_mix];"
                "[bgm][voice_sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=250[ducked];"
                "[voice_mix][ducked]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            map_args = ["-map", "0:v:0", "-map", "[aout]"]

        if subtitle_srt and subtitle_srt.exists():
            cmd += ["-i", str(subtitle_srt)]
            sub_idx = 3 if (bg_music_path and bg_music_path.exists()) else 2
            map_args += ["-map", f"{sub_idx}:s:0", "-c:s", "mov_text"]

        if filter_complex:
            cmd += ["-filter_complex", filter_complex]

        cmd += [
            *map_args,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ]

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if res.returncode != 0:
            # Retry without mov_text subtitle stream if special characters caused mux warning
            fallback_cmd = [
                ff, "-y", "-i", str(concat_video), "-i", str(voice_audio_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", "-shortest",
                str(out_mp4),
            ]
            subprocess.run(fallback_cmd, check=True, capture_output=True, text=True, timeout=240)

    return {
        "output_video_path": str(out_mp4),
        "file_size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "clips_assembled": len(clip_paths),
        "music_ducked": bool(bg_music_path and bg_music_path.exists()),
    }
