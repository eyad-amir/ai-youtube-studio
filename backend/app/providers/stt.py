"""Subtitle generation & audio alignment (Faster Whisper optional + timed scene SRT)."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any


def _format_srt_ts(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hh = ms // 3_600_000
    mm = (ms % 3_600_000) // 60_000
    ss = (ms % 60_000) // 1000
    rem = ms % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{rem:03d}"


def split_caption_chunks(text: str, max_words: int = 9) -> list[str]:
    clean = re.sub(r"\[[A-Z0-9 _\-]+\]", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        return []
    sentences = re.split(r"(?<=[.!?؟،])\s+", clean)
    chunks: list[str] = []
    for s in sentences:
        words = s.split()
        for i in range(0, len(words), max_words):
            chunk = " ".join(words[i : i + max_words]).strip()
            if chunk:
                chunks.append(chunk)
    return chunks


def generate_srt_from_scenes(scenes: list[dict[str, Any]], output_srt: Path) -> dict[str, Any]:
    """Generates clean, non-overlapping UTF-8 SRT subtitles synchronized to scene durations."""
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    cursor = 0.0
    idx = 1

    for scene in scenes:
        dur = max(1.0, float(scene.get("duration_sec", 5.0)))
        narration = str(scene.get("narration", "") or scene.get("on_screen_text", ""))
        chunks = split_caption_chunks(narration, max_words=8)
        if not chunks:
            cursor += dur
            continue
        total_chars = sum(max(1, len(c)) for c in chunks)
        local_t = cursor
        for c in chunks:
            share = dur * (max(1, len(c)) / total_chars)
            start_t = local_t
            end_t = min(cursor + dur - 0.05, local_t + max(0.6, share - 0.04))
            if end_t <= start_t:
                end_t = start_t + 0.5
            entries.append({"index": idx, "start": round(start_t, 3), "end": round(end_t, 3), "text": c})
            idx += 1
            local_t = end_t + 0.04
        cursor += dur

    lines: list[str] = []
    for e in entries:
        lines.append(str(e["index"]))
        lines.append(f"{_format_srt_ts(e['start'])} --> {_format_srt_ts(e['end'])}")
        lines.append(e["text"])
        lines.append("")

    output_srt.write_text("\n".join(lines), encoding="utf-8")
    return {
        "subtitle_path": str(output_srt),
        "provider_used": "deterministic_scene_aligner",
        "cue_count": len(entries),
        "total_duration_sec": round(cursor, 2),
        "faster_whisper_available": importlib.util.find_spec("faster_whisper") is not None,
    }


def validate_srt_file(srt_path: Path) -> dict[str, Any]:
    if not srt_path.exists():
        return {"valid": False, "cue_count": 0, "errors": ["SRT file missing"]}
    content = srt_path.read_text(encoding="utf-8", errors="replace")
    ts_re = re.compile(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})")
    matches = ts_re.findall(content)
    if not matches:
        return {"valid": False, "cue_count": 0, "errors": ["No valid SRT timestamps found"]}

    def to_sec(ts: str) -> float:
        h, m, rest = ts.split(":")
        s, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

    errors: list[str] = []
    prev_end = -1.0
    for i, (st, en) in enumerate(matches, start=1):
        s_val = to_sec(st)
        e_val = to_sec(en)
        if e_val <= s_val:
            errors.append(f"Cue {i}: end time <= start time")
        if s_val < prev_end - 0.02:
            errors.append(f"Cue {i}: overlaps previous cue")
        prev_end = e_val

    return {"valid": len(errors) == 0, "cue_count": len(matches), "errors": errors}
