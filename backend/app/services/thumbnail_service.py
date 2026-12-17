"""1280x720 Thumbnail Studio with 6 styles, Arabic RTL support, and transparent heuristic scoring."""
from __future__ import annotations

import json
import uuid
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat

from app.database import Database, utc_now_iso
from app.services.video_renderer import has_arabic_chars, load_font, shape_text

THUMBNAIL_STYLES: dict[str, dict[str, Any]] = {
    "curiosity": {
        "label": "Curiosity-Driven",
        "bg_left": (15, 23, 42),
        "bg_right": (88, 28, 135),
        "accent": (250, 204, 21),
        "badge": "A CLOSER LOOK",
    },
    "comparison": {
        "label": "Comparison-Based",
        "bg_left": (14, 116, 144),
        "bg_right": (185, 28, 28),
        "accent": (255, 255, 255),
        "badge": "VS",
    },
    "cinematic": {
        "label": "Cinematic Story",
        "bg_left": (12, 10, 9),
        "bg_right": (69, 26, 3),
        "accent": (245, 158, 11),
        "badge": "STORY",
    },
    "minimalist": {
        "label": "Minimalist Editorial",
        "bg_left": (24, 24, 27),
        "bg_right": (39, 39, 42),
        "accent": (56, 189, 248),
        "badge": "DEEP DIVE",
    },
    "character_focus": {
        "label": "Character / Mascot Focused",
        "bg_left": (30, 27, 75),
        "bg_right": (15, 23, 42),
        "accent": (52, 211, 153),
        "badge": "CHARACTER STUDY",
    },
    "data_focused": {
        "label": "Data & Benchmarks",
        "bg_left": (6, 78, 59),
        "bg_right": (15, 23, 42),
        "accent": (45, 212, 191),
        "badge": "BY THE NUMBERS",
    },
}


def compute_thumbnail_heuristic_score(img: Image.Image, headline: str) -> tuple[float, dict[str, Any]]:
    """Transparent visual readability heuristic — explicitly NOT a predicted YouTube CTR."""
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    contrast_std = stat.stddev[0]
    words = [w for w in headline.strip().split() if w]
    word_count = len(words)

    contrast_pts = min(35.0, round((contrast_std / 75.0) * 35.0, 1))
    conciseness_pts = 30.0 if 2 <= word_count <= 5 else (22.0 if word_count <= 8 else 12.0)
    mobile_readability_pts = 20.0 if len(headline) <= 38 else 12.0
    composition_pts = 15.0 if img.size == (1280, 720) else 8.0
    total = round(min(100.0, contrast_pts + conciseness_pts + mobile_readability_pts + composition_pts), 1)

    breakdown = {
        "contrast_score_max35": contrast_pts,
        "conciseness_score_max30": conciseness_pts,
        "mobile_readability_max20": mobile_readability_pts,
        "resolution_compliance_max15": composition_pts,
        "word_count": word_count,
        "disclaimer": "Transparent visual readability heuristic only — NOT a predicted YouTube CTR.",
    }
    return total, breakdown


class ThumbnailService:
    def __init__(self, database: Database):
        self.db = database

    def generate_thumbnail_image(
        self,
        out_path: Path,
        style: str,
        headline: str,
        subtext: str = "",
        badge_override: str | None = None,
        brand_name: str = "",
        mascot_image_path: Path | None = None,
    ) -> tuple[Path, float, dict[str, Any]]:
        w, h = 1280, 720
        spec = THUMBNAIL_STYLES.get(style, THUMBNAIL_STYLES["curiosity"])
        left_c = spec["bg_left"]
        right_c = spec["bg_right"]
        accent = spec["accent"]

        img = Image.new("RGB", (w, h), left_c)
        draw = ImageDraw.Draw(img)

        if style == "comparison":
            draw.polygon([(0, 0), (int(w * 0.54), 0), (int(w * 0.46), h), (0, h)], fill=left_c)
            draw.polygon([(int(w * 0.54), 0), (w, 0), (w, h), (int(w * 0.46), h)], fill=right_c)
            draw.line([(int(w * 0.54), 0), (int(w * 0.46), h)], fill=accent, width=10)
        else:
            for x in range(w):
                r_ratio = x / max(1, w - 1)
                c = tuple(int(left_c[i] + (right_c[i] - left_c[i]) * r_ratio) for i in range(3))
                draw.line([(x, 0), (x, h)], fill=c)

        if style == "cinematic" and not mascot_image_path:
            # Original night landscape, kept outside the text safe area.
            draw.ellipse((801,85,1151,435),fill="#ffdb9e")
            draw.polygon([(610,520),(805,331),(876,404),(1000,275),(1280,482),(1280,720),(610,720)],fill="#643845")
            draw.polygon([(480,720),(832,489),(946,535),(1280,375),(1280,720)],fill="#291e36")
            draw.polygon([(684,720),(1030,580),(1280,650),(1280,720)],fill="#110f1a")
            draw.ellipse((997,391,1039,436),fill="#110f1a")
            draw.polygon([(995,433),(1036,433),(1070,575),(1046,565),(1050,628),(1030,628),(1015,547),(994,628),(976,628),(984,551),(950,574)],fill="#110f1a")

        # Optional reusable character/mascot overlay on right side
        if mascot_image_path and mascot_image_path.exists():
            try:
                m_img = Image.open(mascot_image_path).convert("RGBA")
                m_img.thumbnail((460, 620), Image.Resampling.LANCZOS)
                img.paste(m_img, (w - m_img.width - 40, h - m_img.height), m_img)
            except Exception:
                pass
        elif style == "data_focused":
            # Crisp decorative bar graphic on right side
            bars = [(840, 480, 920, 620), (950, 340, 1030, 620), (1060, 210, 1140, 620)]
            for idx, box in enumerate(bars):
                draw.rounded_rectangle(box, radius=10, fill=accent if idx == 2 else (51, 65, 85))
        elif style == "character_focus":
            draw.ellipse([810, 130, 1210, 530], outline=accent, width=8)
            draw.ellipse([850, 170, 1170, 490], fill=(30, 41, 59))
            draw.ellipse((943,220,1077,354),fill=accent)
            draw.chord((885,357,1135,562),180,360,fill=accent)

        # Badge pill
        badge = badge_override or spec["badge"]
        is_ar = has_arabic_chars(headline) or has_arabic_chars(subtext)
        badge_font = load_font(34, bold=True, arabic=has_arabic_chars(badge))
        badge_w = int(draw.textlength(shape_text(badge),font=badge_font)) + 48
        draw.rounded_rectangle([64, 56, 64+badge_w, 124], radius=14, fill=accent)
        badge_color = (15, 23, 42) if sum(accent) > 380 else (255, 255, 255)
        draw.text((88, 70), shape_text(badge), fill=badge_color, font=badge_font)

        # Headline with bold dark drop shadow for mobile readability
        hl_font = load_font(84, bold=True, arabic=is_ar)
        lines = textwrap.wrap(headline.strip(), width=16 if is_ar else 18)[:3]
        max_width = 700 if style in {"cinematic", "character_focus", "data_focused"} or mascot_image_path else 1120
        for size in range(94, 34, -2):
            hl_font = load_font(size, bold=True, arabic=is_ar)
            if all(draw.textlength(shape_text(line), font=hl_font) <= max_width for line in lines):
                break
        y = 175
        for ln in lines:
            shaped = shape_text(ln)
            x = 64 + max_width - draw.textlength(shaped,font=hl_font) if is_ar else 64
            draw.text((x+6, y + 6), shaped, fill=(0, 0, 0), font=hl_font)
            draw.text((x, y), shaped, fill=(255, 255, 255), font=hl_font)
            y += 102

        if subtext.strip():
            sub_font = load_font(42, bold=True, arabic=has_arabic_chars(subtext))
            subline = shape_text(subtext[:48])
            for size in range(42, 17, -2):
                sub_font=load_font(size,bold=True,arabic=has_arabic_chars(subtext))
                if draw.textlength(subline,font=sub_font) <= max_width:
                    break
            draw.text((66, min(y + 18, 560)), subline, fill=accent, font=sub_font)

        if brand_name.strip():
            bf = load_font(28, bold=True, arabic=has_arabic_chars(brand_name))
            draw.text((64, 650), shape_text(brand_name[:32]), fill=(203, 213, 225), font=bf)

        # Accent border frame
        draw.rectangle([8, 8, w - 8, h - 8], outline=accent, width=6)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(out_path), "PNG")
        score, breakdown = compute_thumbnail_heuristic_score(img, headline)
        return out_path, score, breakdown

    def generate_variants_for_project(
        self,
        project_id: str,
        headline: str | None = None,
        subtext: str = "",
        styles: list[str] | None = None,
        brand_name: str = "",
        mascot_asset_id: str | None = None,
    ) -> list[dict[str, Any]]:
        proj = self.db.fetch_one("SELECT * FROM projects WHERE id = ?", (project_id,))
        if not proj:
            raise ValueError(f"Project not found: {project_id}")

        thumbs_dir = Path(proj["project_dir"]) / "thumbnails"
        thumbs_dir.mkdir(parents=True, exist_ok=True)

        mascot_path = None
        if mascot_asset_id:
            a = self.db.fetch_one("SELECT file_path FROM assets WHERE id = ?", (mascot_asset_id,))
            if a and Path(a["file_path"]).exists():
                mascot_path = Path(a["file_path"])

        chosen_styles = list(dict.fromkeys(styles or THUMBNAIL_STYLES))
        if any(style not in THUMBNAIL_STYLES for style in chosen_styles):
            raise ValueError("Unknown thumbnail style")
        batch_id = uuid.uuid4().hex[:12]
        hl = (headline or proj["title"])[:54]
        lang = proj.get("language", "en")
        now = utc_now_iso()
        results: list[dict[str, Any]] = []

        for style in chosen_styles:
            out_file = thumbs_dir / f"thumb_{style}_{batch_id}.png"
            _, score, breakdown = self.generate_thumbnail_image(
                out_path=out_file,
                style=style,
                headline=hl,
                subtext=subtext or proj.get("category", ""),
                brand_name=brand_name,
                mascot_image_path=mascot_path,
            )
            cfg = {"headline": hl, "subtext": subtext, "style": style, "brand_name": brand_name}
            tid = self.db.execute(
                """
                INSERT INTO thumbnails (
                    project_id, style, headline, subtext, language, file_path,
                    config_json, heuristic_score, heuristic_breakdown_json, is_selected, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (project_id, style, hl, subtext, lang, str(out_file), json.dumps(cfg, ensure_ascii=False), score, json.dumps(breakdown), now),
            )
            results.append(
                {
                    "id": tid,
                    "project_id": project_id,
                    "style": style,
                    "headline": hl,
                    "subtext": subtext,
                    "language": lang,
                    "file_path": str(out_file),
                    "heuristic_score": score,
                    "heuristic_breakdown": breakdown,
                    "is_selected": False,
                }
            )

        results.sort(key=lambda x: x["heuristic_score"], reverse=True)
        if results:
            self.select_thumbnail(results[0]["id"])
            results[0]["is_selected"] = True
        return results

    def list_project_thumbnails(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetch_all(
            "SELECT * FROM thumbnails WHERE project_id = ? ORDER BY is_selected DESC, heuristic_score DESC",
            (project_id,),
        )
        for r in rows:
            r["is_selected"] = bool(r["is_selected"])
            r["heuristic_breakdown"] = json.loads(r.get("heuristic_breakdown_json") or "{}")
            r["config"] = json.loads(r.get("config_json") or "{}")
        return rows

    def select_thumbnail(self, thumbnail_id: int) -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM thumbnails WHERE id = ?", (thumbnail_id,))
        if not row:
            raise ValueError("Thumbnail not found.")
        self.db.execute("UPDATE thumbnails SET is_selected = 0 WHERE project_id = ?", (row["project_id"],))
        self.db.execute("UPDATE thumbnails SET is_selected = 1 WHERE id = ?", (thumbnail_id,))
        self.db.execute(
            "UPDATE projects SET selected_thumbnail_id = ?, updated_at = ? WHERE id = ?",
            (thumbnail_id, utc_now_iso(), row["project_id"]),
        )
        row["is_selected"] = True
        return row
