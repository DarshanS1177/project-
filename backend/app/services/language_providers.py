"""Free, keyless text translation for WeatherGPT."""

from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

from app.core.config import get_settings
from app.services.offline_translations import offline_lookup

logger = logging.getLogger(__name__)

_TRANSLATION_CACHE: dict[tuple[str, str], tuple[str, str]] = {}
_MYMEMORY_QUOTA_HIT = False
_MYMEMORY_UNSUPPORTED = {"brx", "doi", "kok", "ks", "mai", "mni", "sat", "sa"}

TRANSLATION_UNAVAILABLE = {
    "hi": "अभी हिंदी में अनुवाद उपलब्ध नहीं है। थोड़ी देर बाद फिर कोशिश करें।",
    "kn": "ಈಗ ಕನ್ನಡ ಅನುವಾದ ಲಭ್ಯವಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "mr": "सध्या मराठी अनुवाद उपलब्ध नाही. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
    "ta": "தமிழ் மொழிபெயர்ப்பு இப்போது கிடைக்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.",
    "te": "ప్రస్తుతం తెలుగు అనువాదం అందుబాటులో లేదు. కొంత సమయం తర్వాత మళ్లీ ప్రయత్నించండి.",
    "bn": "এখন বাংলা অনুবাদ পাওয়া যাচ্ছে না। একটু পরে আবার চেষ্টা করুন।",
    "gu": "હાલમાં ગુજરાતી અનુવાદ ઉપલબ્ધ નથી. થોડી વાર પછી ફરી પ્રયાસ કરો.",
    "ml": "ഇപ്പോൾ മലയാളം വിവർത്തനം ലഭ്യമല്ല. കുറച്ച് കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കുക.",
    "or": "ଏବେ ଓଡ଼ିଆ ଅନୁବାଦ ଉପଲବ୍ଧ ନାହିଁ। କିଛି ସମୟ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।",
    "pa": "ਇਸ ਵੇਲੇ ਪੰਜਾਬੀ ਅਨੁਵਾਦ ਉਪਲਬਧ ਨਹੀਂ ਹੈ। ਕੁਝ ਦੇਰ ਬਾਅਦ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।",
    "as": "এতিয়া অসমীয়া অনুবাদ উপলব্ধ নহয়। অলপ পিছত পুনৰ চেষ্টা কৰক।",
    "ne": "अहिले नेपाली अनुवाद उपलब्ध छैन। केही बेरपछि फेरि प्रयास गर्नुहोस्।",
    "ur": "اس وقت اردو ترجمہ دستیاب نہیں ہے۔ کچھ دیر بعد دوبارہ کوشش کریں۔",
    "sd": "هن وقت سنڌي ترجمو موجود ناهي. ٿوري دير کان پوءِ ٻيهر ڪوشش ڪريو.",
    "brx": "अनुवाद सेवा अभी उपलब्ध नहीं है। थोड़ी देर बाद फिर कोशिश करें।",
    "doi": "अनुवाद सेवा हून उपलब्ध नेईं ऐ। थोड़ी देर बाद फिर कोशिश करो।",
    "kok": "भाशांतर सेवा सध्या उपलब्ध ना. थोड्या वेळान उपरांत परत यत्न करात.",
    "ks": "ترجمہ سروس چھِ نہٕ۔ تھوڑی دیر بعد دوبارہ کوشش کریو۔",
    "mai": "अनुवाद सेवा एखन उपलब्ध नहि अछि। किछु समय बाद फेर प्रयास करू।",
    "mni": "ꯇ꯭ꯔꯥꯟꯁꯂꯦꯁꯟ ꯁꯔꯚꯤꯁ ꯃꯐꯝ ꯗꯥ ꯐꯪꯗꯦ꯫ ꯈꯔ ꯃꯇꯝ ꯄꯥꯛꯅ ꯑꯃꯨꯛ ꯍꯣꯠꯅꯕꯤꯌꯨ꯫",
    "sat": "ᱛᱟᱨᱡᱚᱢᱟ ᱥᱮᱵᱟ ᱱᱤᱛ ᱵᱟᱹᱱᱩᱜᱼᱟ। ᱛᱤᱱᱟᱹᱜ ᱛᱟᱭᱚᱢ ᱫᱚᱦᱚᱲ ᱪᱮᱥᱴᱟ ᱢᱮ।",
    "sa": "अनुवादसेवा इदानीं नोपलब्धा। किञ्चित्कालानन्तरं पुनः प्रयतताम्।",
}


def _split_for_mymemory(text: str, limit: int = 450) -> list[str]:
    """Split text into chunks below the provider's 500-byte request limit."""
    sentences = re.split(r"(?<=[.!?;।])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        words = sentence.split()
        for word in words:
            candidate = f"{current} {word}".strip()
            if len(candidate.encode("utf-8")) <= limit:
                current = candidate
                continue
            if current:
                chunks.append(current)
            if len(word.encode("utf-8")) <= limit:
                current = word
                continue
            piece = ""
            for char in word:
                if len((piece + char).encode("utf-8")) > limit:
                    chunks.append(piece)
                    piece = char
                else:
                    piece += char
            current = piece
    if current:
        chunks.append(current)
    return chunks


async def _translate_mymemory(text: str, target_language: str) -> tuple[Optional[str], Optional[str]]:
    """Translate through the public MyMemory endpoint; no account or billing key is used."""
    global _MYMEMORY_QUOTA_HIT
    code = (target_language or "en").split("-")[0].lower()
    code = "or" if code == "od" else code
    if code in _MYMEMORY_UNSUPPORTED:
        return None, f"Translation is not available for '{code}' on the free service."
    if _MYMEMORY_QUOTA_HIT:
        return None, "The free translation service has reached its daily limit."

    output: list[str] = []
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=max(settings.http_timeout_seconds, 10.0)) as client:
            for chunk in _split_for_mymemory(text):
                response = await client.get(
                    "https://api.mymemory.translated.net/get",
                    params={"q": chunk, "langpair": f"en|{code}"},
                )
                response.raise_for_status()
                data = response.json()
                translated = ((data.get("responseData") or {}).get("translatedText") or "").strip()
                upper = translated.upper()
                if "MYMEMORY WARNING" in upper or "ALL AVAILABLE FREE TRANSLATIONS" in upper:
                    _MYMEMORY_QUOTA_HIT = True
                    return None, "The free translation service has reached its daily limit."
                if not translated or "INVALID" in upper[:40] or str(data.get("responseStatus")) not in ("200", "None"):
                    return None, f"Free translation returned no result ({data.get('responseStatus')})."
                output.append(translated)
        result = " ".join(output).strip()
        if not result or result.casefold() == text.strip().casefold():
            return None, "Free translation returned no translated text."
        return result, None
    except Exception as exc:
        logger.info("Free translation is temporarily unavailable: %s", exc)
        return None, "Free translation service is temporarily unavailable."


async def _translate_sarvam(text: str, target_language: str) -> tuple[Optional[str], Optional[str]]:
    """Use Sarvam's context-aware Indic translation models when configured."""
    settings = get_settings()
    if not settings.sarvam_api_key:
        return None, "Sarvam translation is not configured."
    code = (target_language or "en").split("-")[0].lower()
    code = "or" if code == "od" else code
    language_names = {
        "hi": "hi-IN", "kn": "kn-IN", "ta": "ta-IN", "te": "te-IN",
        "mr": "mr-IN", "bn": "bn-IN", "gu": "gu-IN", "ml": "ml-IN",
        "or": "od-IN", "pa": "pa-IN", "as": "as-IN", "brx": "brx-IN",
        "doi": "doi-IN", "kok": "kok-IN", "ks": "ks-IN", "mai": "mai-IN",
        "mni": "mni-IN", "ne": "ne-IN", "sa": "sa-IN", "sat": "sat-IN",
        "sd": "sd-IN", "ur": "ur-IN",
    }
    target = language_names.get(code)
    if not target:
        return None, f"Sarvam translation does not support '{code}'."
    # Mayura supports natural conversational output for the 11 common languages;
    # Sarvam Translate covers the remaining scheduled Indian languages.
    mayura_languages = {"hi", "kn", "ta", "te", "mr", "bn", "gu", "ml", "or", "pa"}
    model = "mayura:v1" if code in mayura_languages else "sarvam-translate:v1"
    payload = {
        "input": text.strip(),
        "source_language_code": "en-IN",
        "target_language_code": target,
        "model": model,
        "mode": "modern-colloquial" if model == "mayura:v1" else "formal",
    }
    try:
        # Respect the provider's model-specific request limits while keeping sentence
        # boundaries intact as much as possible.
        limit = 950 if model == "mayura:v1" else 1900
        translated_chunks: list[str] = []
        async with httpx.AsyncClient(timeout=max(settings.http_timeout_seconds, 15.0)) as client:
            for chunk in _split_for_mymemory(text, limit=limit):
                chunk_payload = {**payload, "input": chunk}
                response = await client.post(
                    "https://api.sarvam.ai/translate",
                    headers={"api-subscription-key": settings.sarvam_api_key},
                    json=chunk_payload,
                )
                response.raise_for_status()
                translated = (response.json().get("translated_text") or "").strip()
                if not translated:
                    return None, "Sarvam returned an empty translation."
                translated_chunks.append(translated)
        return " ".join(translated_chunks), None
    except Exception as exc:
        logger.info("Sarvam translation request failed: %s", type(exc).__name__)
        return None, "Sarvam translation is temporarily unavailable."



async def _translate_gemini(text: str, target_language: str) -> tuple[Optional[str], Optional[str]]:
    """Translate short weather/alert text natively via Gemini when GEMINI_API_KEY is configured."""
    settings = get_settings()
    api_key = (getattr(settings, "gemini_api_key", "") or "").strip()
    if not api_key:
        return None, "Gemini translation not configured."
    lang_names = {
        "hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu",
        "ml": "Malayalam", "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati",
        "pa": "Punjabi", "or": "Odia", "ur": "Urdu",
    }
    code = (target_language or "en").split("-")[0].lower()
    code = "or" if code == "od" else code
    lang_label = lang_names.get(code)
    if not lang_label:
        return None, f"Unsupported language {code}"

    import asyncio

    def _call() -> str:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=getattr(settings, "gemini_model", "gemini-2.5-flash") or "gemini-2.5-flash",
            contents=f"Translate the following weather alert/advisory text completely into natural {lang_label} (no half-English sentences, preserve numbers/units accurately). Return ONLY the translated text:\n\n{text}",
            config=types.GenerateContentConfig(temperature=0.1, max_output_tokens=400),
        )
        return (getattr(resp, "text", None) or "").strip()

    try:
        out = await asyncio.to_thread(_call)
        if out:
            return out, None
    except Exception as exc:
        logger.debug("Gemini translation fallback failed: %s", exc)
    return None, "Gemini translation unavailable."


async def translate_text(
    text: str, target_language: str, use_free: bool = True
) -> tuple[Optional[str], str, Optional[str]]:
    """Translate using curated phrases, configured Indic AI, then a free fallback."""
    code = (target_language or "en").split("-")[0].lower()
    code = "or" if code == "od" else code
    if code == "en" or not text or not text.strip():
        return text, "native_en", None

    key = (code, text)
    cached = _TRANSLATION_CACHE.get(key)
    if cached:
        return cached[0], cached[1], None

    # Curated exact phrases are the most reliable offline option. For new sentences,
    # prefer Sarvam's context-aware Indic models before the generic free fallback.
    local = offline_lookup(text, code)
    if local:
        _TRANSLATION_CACHE[key] = (local, "offline_dictionary")
        return local, "offline_dictionary", None

    translated, sarvam_error = await _translate_sarvam(text, code)
    if translated:
        _TRANSLATION_CACHE[key] = (translated, "sarvam_indic")
        return translated, "sarvam_indic", None

    translated_gem, _ = await _translate_gemini(text, code)
    if translated_gem:
        _TRANSLATION_CACHE[key] = (translated_gem, "gemini_translate")
        return translated_gem, "gemini_translate", None

    if not use_free:
        return None, "unavailable", "Translation is disabled."

    translated, error = await _translate_mymemory(text, code)
    if translated:
        _TRANSLATION_CACHE[key] = (translated, "mymemory_free")
        return translated, "mymemory_free", None
    return None, "unavailable", error
