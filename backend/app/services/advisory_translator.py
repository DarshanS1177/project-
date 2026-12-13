"""Translate the farming advisory into the selected language.

Order per string: curated offline phrases -> Sarvam Indic translation (if configured) -> MyMemory fallback.
Only human-readable fields are translated (never dates, numbers, location names or keys).
Unique strings are translated once and applied everywhere.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any

from app.services.language_providers import translate_text
from app.services.offline_translations import PARTIAL_NOTICE, offline_lookup

_CROP_PLAN_FIELDS = (
    "name", "best_sowing_period", "usual_harvest_period",
    "typical_duration", "season_status", "regional_note",
)


def _collect_refs(advisory: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    refs: list[tuple[dict[str, Any], str]] = []
    for item in advisory.get("activities", []):
        refs += [(item, "activity"), (item, "advice")]
    plan = advisory.get("crop_plan") or {}
    refs += [(plan, k) for k in _CROP_PLAN_FIELDS if k in plan]
    windows = advisory.get("next_10_day_windows") or {}
    if "note" in windows:
        refs.append((windows, "note"))
    for k in ("sowing_note", "source"):
        if k in advisory:
            refs.append((advisory, k))
    labels = advisory.get("ui_labels") or {}
    refs += [(labels, k) for k in labels]
    return [(c, k) for c, k in refs if isinstance(c.get(k), str) and re.search(r"[A-Za-z]{2,}", c[k])]


async def translate_advisory(advisory: dict[str, Any], language: str) -> dict[str, Any]:
    code = (language or "en").split("-")[0].lower()
    code = "or" if code == "od" else code
    advisory["language"] = language
    if code == "en":
        advisory.update(translation_mode="native_en", translation_available=True)
        return advisory

    refs = _collect_refs(advisory)
    unique = sorted({c[k] for c, k in refs})
    sem = asyncio.Semaphore(4)
    modes: dict[str, str] = {}

    async def one(text: str) -> tuple[str, str | None, str]:
        local = offline_lookup(text, code)
        if local:
            return text, local, "offline_dictionary"
        async with sem:
            translated, mode, _ = await translate_text(text, code)
        return text, translated, mode

    results = await asyncio.gather(*(one(t) for t in unique))
    table: dict[str, str] = {}
    for text, translated, mode in results:
        if translated:
            table[text] = translated
            modes[text] = mode

    for container, key in refs:
        container[key] = table.get(container[key], container[key])

    failed = len(unique) - len(table)
    used = {m for m in modes.values() if m != "offline_dictionary"}
    advisory["translation_mode"] = (sorted(used)[0] if used else "offline_dictionary") if table else "unavailable"
    advisory["translation_available"] = bool(table)
    advisory["translation_failed_count"] = failed
    if not table:
        advisory["translation_notice"] = "translation_unavailable"
    elif failed:
        advisory["translation_partial"] = True
        advisory["translation_notice"] = PARTIAL_NOTICE.get(code, PARTIAL_NOTICE["en"])
    return advisory
