"""Regional Indian-language neural speech using edge-tts with gTTS fallback (zero API key needed)."""

from __future__ import annotations

import asyncio
import io
import logging
import re

import edge_tts
from gtts import gTTS

logger = logging.getLogger(__name__)

EDGE_TTS_VOICES: dict[str, str] = {
    "en": "en-IN-NeerjaNeural",
    "hi": "hi-IN-SwaraNeural",
    "kn": "kn-IN-SapnaNeural",
    "ta": "ta-IN-PallaviNeural",
    "te": "te-IN-ShrutiNeural",
    "ml": "ml-IN-SobhanaNeural",
    "mr": "mr-IN-AarohiNeural",
    "bn": "bn-IN-TanishaaNeural",
    "gu": "gu-IN-DhwaniNeural",
    "pa": "pa-IN-VaaniNeural",
}

GTTS_LANG_MAP: dict[str, str] = {
    "en": "en",
    "hi": "hi",
    "kn": "kn",
    "ta": "ta",
    "te": "te",
    "ml": "ml",
    "mr": "mr",
    "bn": "bn",
    "gu": "gu",
    "pa": "pa",
}


class SpeechProviderError(Exception):
    """Raised when both edge-tts and gTTS fail to produce playable audio."""


def clean_text_for_speech(text: str) -> str:
    """Strip URLs, markdown symbols, slashes, and technical abbreviations for natural TTS."""
    if not text:
        return ""
    cleaned = text
    # Convert markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\((?:https?://|www\.)[^)]+\)", r"\1", cleaned)
    # Remove raw URLs
    cleaned = re.sub(r"https?://\S+|www\.\S+", "", cleaned)
    # Remove markdown formatting tokens
    cleaned = re.sub(r"[*_`~#>\[\]]+", " ", cleaned)
    # Clean common technical units/abbreviations for smoother speech
    cleaned = re.sub(r"°\s*C\b", " degrees Celsius", cleaned)
    cleaned = re.sub(r"°\s*F\b", " degrees Fahrenheit", cleaned)
    cleaned = re.sub(r"\bkm/h\b|\bkmph\b", " kilometres per hour", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"µg/m³|ug/m3", " micrograms per cubic metre", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bAQI\b", "A Q I", cleaned)
    cleaned = re.sub(r"\bUV\b", "U V", cleaned)
    # Replace slashes and pipes with pauses/spaces
    cleaned = re.sub(r"\s*[/|]+\s*", ", ", cleaned)
    # Collapse whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


async def _synthesize_edge_tts(text: str, voice: str) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-4%")
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    audio = b"".join(chunks)
    if not audio:
        raise SpeechProviderError("edge-tts returned empty audio.")
    return audio


def _synthesize_gtts_sync(text: str, lang_code: str) -> bytes:
    buf = io.BytesIO()
    tts = gTTS(text=text, lang=lang_code, slow=False)
    tts.write_to_fp(buf)
    audio = buf.getvalue()
    if not audio:
        raise SpeechProviderError("gTTS returned empty audio.")
    return audio


async def synthesize_local_language_speech(text: str, language: str) -> bytes:
    """Return MP3 speech in a natural Indian-language voice via edge-tts (with gTTS fallback)."""
    code = (language or "en").split("-")[0].lower()
    if code not in EDGE_TTS_VOICES:
        raise SpeechProviderError(f"Speech synthesis is not supported for language '{code}'.")

    spoken_text = clean_text_for_speech(text)
    if not spoken_text:
        raise SpeechProviderError("No speakable text remained after cleaning.")

    voice = EDGE_TTS_VOICES[code]
    try:
        return await _synthesize_edge_tts(spoken_text, voice)
    except Exception as edge_exc:
        logger.warning("edge-tts failed for %s (%s), falling back to gTTS: %s", code, voice, edge_exc)
        gtts_lang = GTTS_LANG_MAP.get(code, "en")
        try:
            return await asyncio.to_thread(_synthesize_gtts_sync, spoken_text, gtts_lang)
        except Exception as gtts_exc:
            logger.warning("gTTS fallback also failed for %s: %s", code, gtts_exc)
            raise SpeechProviderError("Speech synthesis is temporarily unavailable.") from gtts_exc
