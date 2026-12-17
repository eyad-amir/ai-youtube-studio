"""Render original editorial demos in a dedicated empty studio, outside Git."""

import sys, os, json, time, random, shutil, subprocess
from pathlib import Path

root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=False)
for key in ("DATA", "PROJECTS", "ASSETS"):
    os.environ[f"AIYT_{key}_DIR"] = str(root / "runtime" / key)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from PIL import Image, ImageDraw, ImageFont
from app.database import db, utc_now_iso
from app.migrations.runner import run_migrations
from app.services.production_service import ProductionService
from app.services.video_renderer import shape_text
from app.core.hardware import find_ffmpeg_executable

run_migrations(db)
studio = ProductionService(db)
spec = "https://www.nvidia.com/en-us/geforce/graphics-cards/30-series/rtx-3060-3060ti/"
cases = [
    (
        "Memory",
        "RTX 3060 | 8 GB vs 12 GB",
        "ar-EG",
        "gpu_tech_comparison",
        [
            (
                "نفس الاسم، نسختين",
                "ممكن تشتري كارت تلاتين ستين، وتكتشف إنك جبت نسخة مختلفة عن اللي شوفتها في المراجعة.",
            ),
            (
                "ذاكرة الفيديو",
                "إنفيديا بتعرض نسختين من الكارت المكتبي. واحدة بتمانية جيجا، والتانية باتناشر جيجا.",
            ),
            (
                "عرض ناقل الذاكرة",
                "الفرق كمان في عرض الناقل. مية تمانية وعشرين بِت لنسخة التمانية، ومية اتنين وتسعين بِت للتانية.",
            ),
            (
                "قبل ما تشتري",
                "اطلب رقم الموديل من البايع، وطابقه مع صفحة الشركة. الأرقام دي لوحدها مش قياس للفريمات.",
            ),
        ],
    ),
    (
        "Beacon",
        "Mira and the Last Beacon",
        "en",
        "gaming_character_story",
        [
            (
                "The last charge",
                "Mira had one charge left. She could save her game, or light the beacon across the flooded valley.",
            ),
            (
                "A borrowed signal",
                "Every night, a second player had flashed a little code across the water. Two quick lights. One slow.",
            ),
            (
                "No checkpoint",
                "Tonight the other tower was dark. Mira closed the save menu and sent the code herself.",
            ),
            (
                "Player two",
                "Three lights answered from the hills. The other player had made it out, and was showing her the way home.",
            ),
        ],
    ),
    (
        "Short",
        "One name. Two memory sizes.",
        "en",
        "youtube_shorts",
        [
            (
                "Same name",
                "Two desktop graphics cards. Both say R T X thirty sixty. Are they the same?",
            ),
            (
                "Check memory",
                "Nvidia lists both eight and twelve gigabytes. Look past the model name.",
            ),
            (
                "Check the bus",
                "The eight gigabyte model has a narrower memory bus. Check the exact card before using a review.",
            ),
        ],
    ),
]
for name, title, lang, template, lines in reversed(cases):
    short = name == "Short"
    story = name == "Beacon"
    target = root / name
    target.mkdir()
    p = studio.create_project(
        topic=title,
        title=title,
        language=lang,
        category="Original fiction" if story else "Technology",
        template=template,
        format_type="short" if short else "long_form",
        fps=24,
    )
    pid = p["id"]
    folder = Path(p["project_dir"])
    source = [
        dict(
            title="Original fictional game concept, story and procedural artwork"
            if story
            else "NVIDIA GeForce RTX 3060 Family, desktop specifications",
            url="local://original-fiction" if story else spec,
            reliability="original_fiction" if story else "manufacturer",
            retrieved_at=utc_now_iso(),
            excerpt="Original scene script in script.txt"
            if story
            else "Desktop RTX 3060 memory size and interface width. 8 GB / 128 bit or 12 GB / 192 bit. No benchmark claims.",
        )
    ]
    db.execute(
        "UPDATE projects SET sources_json=? WHERE id=?", (json.dumps(source), pid)
    )
    (folder / "sources.json").write_text(json.dumps(source, indent=2))
    studio.update_script(
        pid, "\n\n".join(f"[{heading}]\n{line}" for heading, line in lines)
    )
    scenes = studio.step_plan_scenes(pid)
    for i, sc in enumerate(scenes):
        w, h = (1080, 1920) if short else (1920, 1080)
        img = Image.new("RGB", (w, h), "#091622")
        d = ImageDraw.Draw(img)

        def label(x, y, text, size, color="#ffefd2", bold=True):
            font = ImageFont.truetype(
                "C:/Windows/Fonts/" + ("arialbd.ttf" if bold else "arial.ttf"), size
            )
            d.text((x, y), shape_text(text), anchor="mm", font=font, fill=color)

        mint = "#55e2cb"
        if story:
            rng = random.Random(3)
            for y in range(740):
                k = y / 740
                d.line(
                    (0, y, w, y),
                    fill=(int(11 + 165 * k), int(24 + 70 * k), int(55 + 45 * k)),
                )
            for _ in range(150):
                x, y = rng.randrange(w), rng.randrange(500)
                d.ellipse((x, y, x + 2, y + 2), fill="#f4e4d0")
            d.ellipse((1220 - i * 70, 170, 1480 - i * 70, 430), fill="#ffdaaa")
            for level in range(3):
                points = [
                    (x, 480 + 87 * level + rng.randint(-115, 100))
                    for x in range(-100, 2200, 145)
                ]
                d.polygon(
                    points + [(2100, 780), (-100, 780)],
                    fill=["#694361", "#402f50", "#202642"][level],
                )
            for x in [420, 1490]:
                d.polygon(
                    [(x - 55, 740), (x - 22, 420), (x + 22, 420), (x + 55, 740)],
                    fill="#0d182b",
                )
                d.rectangle((x - 42, 402, x + 42, 420), fill="#101727")
                d.rectangle(
                    (x - 24, 366, x + 24, 401),
                    fill="#ffc677"
                    if (i == 1 or (i == 2 and x == 420) or i == 3)
                    else "#202737",
                )
                d.polygon([(x - 47, 366), (x, 327), (x + 47, 366)], fill="#101727")
            for j in range(230):
                x, y = rng.randrange(w), rng.randrange(785, h)
                d.line((x, y, x + rng.randrange(10, 125), y), fill="#25334a", width=2)
            if i == 3:
                for x in [980, 1040, 1100]:
                    d.ellipse((x, 560, x + 15, 575), fill="#ffde8f")
            label(960, 126, lines[i][0].upper(), 54)
            label(960, 925, "M I R A    /    " + str(i + 1).zfill(2), 30, mint)
        else:
            for x in range(0, w, 72):
                d.line((x, 0, x, h), fill="#112535")
            label(w // 2, int(h * 0.17), "GEFORCE   /   RTX 3060", 42, mint)
            label(w // 2, int(h * 0.29), lines[i][0], 74)
            vals = [
                ("8 GB", "12 GB"),
                ("8 GB", "12 GB"),
                ("128 bit", "192 bit"),
                ("SKU", "CHECK"),
            ][i]
            for j, v in enumerate(vals):
                x = int(w * (0.29 + 0.42 * j)) if not short else w // 2
                y = int(h * 0.60) if not short else int(h * (0.46 + 0.21 * j))
                color = [mint, "#ffb264"][j]
                d.rounded_rectangle(
                    (x - 350, y - 150, x + 350, y + 150),
                    32,
                    fill="#102636",
                    outline=color,
                    width=4,
                )
                label(x, y - 36, v, 100, color)
                if i in [1, 2]:
                    for b in range(8 + 4 * j):
                        d.rectangle(
                            (x - 264 + b * 44, y + 63, x - 229 + b * 44, y + 88),
                            fill=color,
                        )
                else:
                    label(
                        x,
                        y + 68,
                        ["MODEL A", "MODEL B"][j]
                        if i == 0
                        else ["SELLER", "MANUFACTURER"][j],
                        27,
                    )
            label(
                w // 2,
                int(h * 0.84),
                "SOURCE    /    NVIDIA DESKTOP SPECS",
                26,
                "#bccddc",
                False,
            )
        art = target / f"art-{i}.png"
        img.save(art)
        asset = studio.asset_service.register_file(
            art, art.name, license_type="generated_local"
        )
        studio.update_scene(
            pid,
            sc["id"],
            {
                "asset_id": asset["id"],
                "visual_type": "full_frame",
                "camera_motion": "zoom_in",
            },
        )
    start = time.monotonic()
    voice = studio.step_generate_voice(
        pid,
        provider="edge_tts",
        voice_name="ar-EG-SalmaNeural" if lang.startswith("ar") else "en-US-GuyNeural",
    )
    print(name, voice["provider_used"], round(time.monotonic() - start, 2), flush=True)
    start = time.monotonic()
    result = studio.step_render_video(pid)
    print(
        name,
        result["encoders_used"],
        round(time.monotonic() - start, 2),
        result["qa_report"]["media_probe"],
        result["qa_report"]["blockers"],
        flush=True,
    )
    for f in [
        "script.txt",
        "metadata.json",
        "sources.json",
        "quality_report.json",
        "subtitles.srt",
        "final_video.mp4",
    ]:
        shutil.copy2(folder / f, target / f)
    shutil.copytree(folder / "thumbnails", target / "thumbnails")
    subprocess.run(
        [
            find_ffmpeg_executable(),
            "-loglevel",
            "error",
            "-ss",
            "2",
            "-i",
            str(target / "final_video.mp4"),
            "-frames:v",
            "1",
            "-vf",
            "scale=480:-2",
            str(target / "preview.jpg"),
        ],
        check=True,
    )
