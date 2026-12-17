"""Zero-cost research collector and category-aware fact verification engine."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

import httpx

from app.core.security import sanitize_untrusted_text
from app.database import utc_now_iso


def detect_research_domain(topic: str, category: str = "") -> str:
    combined = f"{topic} {category}".lower()
    if any(k in combined for k in ("gpu", "rtx", "gtx", "rx ", "nvidia", "amd", "cpu", "fps", "benchmark", "hardware", "pc", "laptop", "كارت", "معالج", "تجميعة", "كرت")):
        return "tech_gpu"
    if any(k in combined for k in ("game", "gaming", "story", "lore", "character", "red dead", "witcher", "elden", "gta", "قصة", "لعبة", "شخصية")):
        return "gaming_story"
    if any(k in combined for k in ("news", "release", "update", "launch", "أخبار", "تحديث")):
        return "tech_news"
    return "general"


def _fetch_wikipedia_sources(topic: str, language: str = "en") -> list[dict[str, Any]]:
    wiki_lang = "ar" if language.startswith("ar") else "en"
    sources: list[dict[str, Any]] = []
    retrieved = utc_now_iso()
    try:
        search_url = f"https://{wiki_lang}.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": topic,
            "srlimit": 3,
            "format": "json",
        }
        headers = {"User-Agent": "AIYouTubeStudio/1.0 (Local Research Tool)"}
        with httpx.Client(timeout=6.0, headers=headers) as client:
            r = client.get(search_url, params=params)
            if r.status_code != 200:
                return []
            results = r.json().get("query", {}).get("search", [])
            for item in results[:3]:
                title = item.get("title", "")
                if not title:
                    continue
                sum_url = f"https://{wiki_lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title)}"
                sr = client.get(sum_url)
                if sr.status_code == 200:
                    data = sr.json()
                    extract = sanitize_untrusted_text(data.get("extract", ""), max_length=900)
                    if extract:
                        sources.append(
                            {
                                "title": data.get("title", title),
                                "url": data.get("content_urls", {}).get("desktop", {}).get("page", f"https://{wiki_lang}.wikipedia.org/wiki/{quote(title)}"),
                                "publisher": f"Wikipedia ({wiki_lang})",
                                "published_date": data.get("timestamp", "unknown"),
                                "retrieved_at": retrieved,
                                "reliability": "reference_encyclopedia",
                                "excerpt": extract,
                            }
                        )
    except Exception:
        return []
    return sources


def build_research_dossier(topic: str, category: str = "General", language: str = "en", custom_notes: str = "") -> dict[str, Any]:
    """Collects public sources, extracts verified statements, and applies domain fact-checking rules."""
    domain = detect_research_domain(topic, category)
    retrieved_at = utc_now_iso()
    sources = _fetch_wikipedia_sources(topic, language)
    if not sources and language.startswith("ar"):
        sources = _fetch_wikipedia_sources(topic, "en")

    extracted_facts: list[dict[str, Any]] = []
    flagged_uncertainties: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []

    for idx, s in enumerate(sources):
        sentences = [seg.strip() for seg in re.split(r"(?<=[.!?؟])\s+", s["excerpt"]) if len(seg.strip()) > 30]
        for sent in sentences[:2]:
            extracted_facts.append(
                {
                    "claim": sent,
                    "source_index": idx,
                    "source_url": s["url"],
                    "status": "sourced",
                    "confidence": "medium",
                }
            )

    if custom_notes.strip():
        safe_notes = sanitize_untrusted_text(custom_notes, max_length=2500)
        sources.append(
            {
                "title": "Creator Provided Research Notes",
                "url": "local://creator-notes",
                "publisher": "Channel Creator",
                "published_date": retrieved_at,
                "retrieved_at": retrieved_at,
                "reliability": "creator_supplied",
                "excerpt": safe_notes,
            }
        )
        for line in [l.strip("-• ") for l in safe_notes.splitlines() if len(l.strip()) > 12][:5]:
            extracted_facts.append(
                {
                    "claim": line,
                    "source_index": len(sources) - 1,
                    "source_url": "local://creator-notes",
                    "status": "creator_provided",
                    "confidence": "high",
                }
            )

    # Apply domain-specific verification rules
    verification_checklist: list[str] = []
    if domain == "tech_gpu":
        verification_checklist = [
            "Verify exact VRAM, bus width, TDP, and architecture from official manufacturer spec sheet.",
            "Record benchmark game, resolution (1080p/1440p), quality preset, and driver date.",
            "Distinguish measured benchmark FPS from estimates — never fabricate FPS numbers.",
            "For Egyptian market pricing (EGP), clearly label Used vs New and verify current local store prices with date.",
        ]
        flagged_uncertainties.append(
            {
                "field": "benchmarks_and_egyptian_pricing",
                "reason": "Hardware FPS numbers and Egyptian market prices (EGP, new vs used) fluctuate rapidly and are not auto-invented. Attach verified benchmark/price notes before publishing.",
                "severity": "high",
            }
        )
    elif domain == "gaming_story":
        verification_checklist = [
            "Preserve chronological order of official game events.",
            "Explicitly label fan theories vs canon lore.",
            "Verify character names, factions, and release dates.",
            "Provide original commentary rather than copying wiki prose verbatim.",
        ]
        flagged_uncertainties.append(
            {
                "field": "lore_vs_theory",
                "reason": "Ensure every speculative point in the script is explicitly marked as theory/interpretation rather than confirmed canon.",
                "severity": "medium",
            }
        )
    else:
        verification_checklist = [
            "Confirm publication dates of all cited statistics.",
            "Verify that every numerical claim maps to an entry in sources.json.",
            "Flag any estimate or personal opinion clearly in narration.",
        ]

    if not sources:
        flagged_uncertainties.append(
            {
                "field": "offline_or_no_external_sources",
                "reason": "No online reference sources were retrieved (offline mode or niche topic). Add creator research notes or source URLs before final production.",
                "severity": "high",
            }
        )
        sources.append(
            {
                "title": f"Local Research Placeholder — {topic}",
                "url": "local://unverified-draft",
                "publisher": "Local Studio (Requires Verification)",
                "published_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "retrieved_at": retrieved_at,
                "reliability": "unverified_draft",
                "excerpt": f"Draft research dossier created offline for '{topic}'. Add verified URLs and facts before publishing.",
            }
        )

    return {
        "topic": topic,
        "category": category,
        "domain": domain,
        "retrieved_at": retrieved_at,
        "sources": sources,
        "facts": extracted_facts,
        "contradictions": contradictions,
        "flagged_uncertainties": flagged_uncertainties,
        "verification_checklist": verification_checklist,
        "requires_human_fact_review": len(flagged_uncertainties) > 0,
    }
