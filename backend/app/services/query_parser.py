"""Tier 2 Query & Role Parser: extracts location, user role, and language."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from app.schemas import RoleType
from app.services.geocoder import INDIAN_GAZETTEER


ROLE_KEYWORDS: dict[RoleType, tuple[str, ...]] = {
    "farmer": (
        "farmer", "farmers", "farming", "crop", "crops", "spray", "spraying", "pesticide",
        "fertilizer", "irrigation", "irrigate", "harvest", "sowing", "paddy", "ragi", "wheat",
        "किसान", "खेती", "फसल", "छिड़काव", "सिंचाई",
        "ರೈತ", "ರೈತರು", "ಕೃಷಿ", "ಬೆಳೆ", "ಸಿಂಪಡಣೆ", "ಸಿಂಪಡಿಸಬಹುದೇ", "ನೀರಾವರಿ",
    ),
    "coast_guard": ("coast guard", "coastguard", "marine patrol", "coastal security"),
    "fisherman": (
        "fisherman", "fishermen", "fishing", "boat", "boats", "vessel", "harbour",
        "harbor", "sail", "sailing", "deep sea", "at sea", "go to sea", "sea conditions",
        "sea safe", "wave height", "tide conditions",
        "मछुआरा", "मछुआरे", "मछुआरों", "नाव",
        "ಮೀನುಗಾರ", "ಮೀನುಗಾರರಿಗೆ", "ದೋಣಿ",
    ),
    "commuter": (
        "commute", "commuter", "commuters", "travel", "traffic", "office", "drive", "driving",
        "bus", "train", "flight", "bike", "umbrella", "raincoat", "road",
        "यात्रा", "दफ्तर", "सड़क", "ट्रैफिक", "छाता",
        "ಪ್ರಯಾಣ", "ಪ್ರಯಾಣಕ್ಕೆ", "ಕಚೇರಿ", "ರಸ್ತೆ", "ಛತ್ರಿ",
    ),
    "student": (
        "student", "students", "school", "college", "campus", "exam", "playground",
        "छात्र", "स्कूल", "कॉलेज",
        "ವಿದ್ಯಾರ್ಥಿ", "ಶಾಲೆ", "ಕಾಲೇಜು",
    ),
    "general": (),
}

SUPPORTED_LANGUAGE_ALIASES = {
    "en": "en",
    "english": "en",
    "hi": "hi",
    "hindi": "hi",
    "kn": "kn",
    "kannada": "kn",
    "ta": "ta",
    "tamil": "ta",
    "te": "te",
    "telugu": "te",
    "ml": "ml",
    "malayalam": "ml",
    "mr": "mr",
    "marathi": "mr",
    "gu": "gu",
    "gujarati": "gu",
    "bn": "bn",
    "bengali": "bn",
    "or": "or",
    "odia": "or",
}


@dataclass
class ParsedQuery:
    raw_query: str
    location_hint: Optional[str]
    role: RoleType
    language: str


# Unicode script blocks -> languages that use that script (first = default guess).
_SCRIPT_BLOCKS: list[tuple[str, str, tuple[str, ...]]] = [
    ("kannada", "\u0c80-\u0cff", ("kn",)),
    ("telugu", "\u0c00-\u0c7f", ("te",)),
    ("tamil", "\u0b80-\u0bff", ("ta",)),
    ("malayalam", "\u0d00-\u0d7f", ("ml",)),
    ("gujarati", "\u0a80-\u0aff", ("gu",)),
    ("gurmukhi", "\u0a00-\u0a7f", ("pa",)),
    ("odia", "\u0b00-\u0b7f", ("or",)),
    ("bengali", "\u0980-\u09ff", ("bn", "as", "mni")),
    ("devanagari", "\u0900-\u097f", ("hi", "mr", "kok", "ne", "mai", "sa", "doi", "brx")),
    ("arabic", "\u0600-\u06ff", ("ur", "sd", "ks")),
    ("olchiki", "\u1c50-\u1c7f", ("sat",)),
    ("meitei", "\uabc0-\uabff", ("mni",)),
]


def _normalize_language(code: Optional[str]) -> Optional[str]:
    if not code or not code.strip():
        return None
    norm = code.strip().lower().split("-")[0]
    if norm == "od":
        norm = "or"
    return SUPPORTED_LANGUAGE_ALIASES.get(norm, norm[:5])


def detect_language(
    query: str,
    explicit_language: Optional[str] = None,
    prefer_explicit: bool = False,
) -> str:
    """Detect the reply language.

    By default the language the user actually WROTE the prompt in wins:
      * Kannada script  -> Kannada, Devanagari -> Hindi/Marathi/..., etc.
      * Plain Latin/English text -> English, even if a regional language is
        selected in the UI dropdown.
    When the script is shared by several languages (e.g. Devanagari) the
    explicit/selected language is used if it belongs to that script.
    ``prefer_explicit=True`` (used for voice, where the transcript may be a
    text placeholder) makes the selected language win instead.
    """
    explicit = _normalize_language(explicit_language)
    if prefer_explicit and explicit:
        return explicit

    # Count letters per script and take the dominant one (handles mixed
    # queries such as Kannada text containing an English place name).
    counts = []
    for _name, block, langs in _SCRIPT_BLOCKS:
        n = len(re.findall(f"[{block}]", query))
        if n:
            counts.append((n, langs))
    if counts:
        counts.sort(key=lambda c: c[0], reverse=True)
        langs = counts[0][1]
        if explicit and explicit in langs:
            return explicit
        return langs[0]

    lowered = query.lower()
    if re.search(r"[a-z]", lowered):
        if "in kannada" in lowered or "kannada" in lowered:
            return "kn"
        if "in hindi" in lowered or "hindi" in lowered:
            return "hi"
        return "en"  # English prompt -> English answer

    # No letters at all (digits/emoji only): fall back to the selected language.
    return explicit or "en"


def _matches_kw(text_lower: str, raw_text: str, kw: str) -> bool:
    if kw.isascii():
        return bool(re.search(rf"\b{re.escape(kw)}\b", text_lower))
    return kw in raw_text


def detect_role(query: str, explicit_role: Optional[RoleType] = None) -> RoleType:
    """Detect user role from explicit field or query keywords (explicit role nouns win)."""
    if explicit_role:
        return explicit_role
    lowered = query.lower()

    # Check explicit persona nouns first so "coastal commuter" or "coastal farmer" stays accurate
    explicit_nouns: list[tuple[RoleType, tuple[str, ...]]] = [
        ("farmer", ("farmer", "farmers", "किसान", "ರೈತ", "ರೈತರು")),
        ("commuter", ("commuter", "commuters", "ಪ್ರಯಾಣ", "ಪ್ರಯಾಣಕ್ಕೆ")),
        ("student", ("student", "students", "छात्र", "ವಿದ್ಯಾರ್ಥಿ")),
        ("coast_guard", ("coast guard", "coastguard", "marine patrol")),
        ("fisherman", ("fisherman", "fishermen", "मछुआरा", "मछुआरे", "मछुआरों", "ಮೀನುಗಾರ", "ಮೀನುಗಾರರಿಗೆ")),
    ]
    for role, nouns in explicit_nouns:
        if any(_matches_kw(lowered, query, kw) for kw in nouns):
            return role

    scores: dict[RoleType, int] = {"farmer": 0, "commuter": 0, "student": 0, "fisherman": 0, "general": 0}
    for role in ("farmer", "commuter", "student", "fisherman"):
        for kw in ROLE_KEYWORDS[role]:
            if _matches_kw(lowered, query, kw):
                scores[role] += 1

    best_role = max(("farmer", "commuter", "student", "fisherman"), key=lambda r: scores[r])
    return best_role if scores[best_role] > 0 else "general"


def extract_location_hint(query: str, explicit_location: Optional[str] = None) -> Optional[str]:
    """Extract location name from explicit input or Indian gazetteer match in query."""
    lowered = query.lower()
    # Match longest known gazetteer key present as a word/phrase in the query
    candidates: list[str] = []
    for key in INDIAN_GAZETTEER:
        if len(key) < 3:
            continue
        if key.isascii():
            if re.search(rf"\b{re.escape(key)}\b", lowered):
                candidates.append(key)
        else:
            if key in query:
                candidates.append(key)
    if candidates:
        best = max(candidates, key=len)
        return INDIAN_GAZETTEER[best].name

    # A location named in the user's message overrides the dashboard's
    # default/current location; use the dashboard location only as fallback.
    # Fallback pattern: "in <City>" or "near <City>" or "at <City>"
    m = re.search(r"\b(?:in|at|near|for|of)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)", query)
    if m:
        return m.group(1).strip()
    return explicit_location.strip() if explicit_location and explicit_location.strip() else None


def parse_query(
    query: str,
    location: Optional[str] = None,
    role: Optional[RoleType] = None,
    language: Optional[str] = None,
    prefer_explicit_language: bool = False,
) -> ParsedQuery:
    """Parse raw query and optional overrides into structured intent."""
    return ParsedQuery(
        raw_query=query.strip(),
        location_hint=extract_location_hint(query, location),
        role=detect_role(query, role),
        language=detect_language(query, language, prefer_explicit_language),
    )
