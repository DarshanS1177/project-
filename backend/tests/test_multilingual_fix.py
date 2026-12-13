"""Language auto-detection + farming advisory translation tests."""
import asyncio
import pytest

from app.services.query_parser import detect_language, parse_query
from app.services.advisory_translator import translate_advisory
from app.services.offline_alert_translations import (
    local_alert_notice,
    local_severity_label,
    translate_local_alert,
)
from app.services import language_providers


def test_kannada_prompt_overrides_english_dropdown():
    assert detect_language("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಮಳೆ ಬರುತ್ತದೆಯೇ?", "en") == "kn"


def test_english_prompt_stays_english_even_if_kannada_selected():
    assert detect_language("Will it rain in Bengaluru today?", "kn") == "en"


def test_mixed_kannada_with_english_place_name():
    assert detect_language("Bengaluru ನಲ್ಲಿ ಹವಾಮಾನ ಹೇಗಿದೆ", "en") == "kn"


def test_shared_script_respects_selected_language():
    assert detect_language("पुणे में बारिश होगी?", "mr") == "mr"
    assert detect_language("दिल्ली में बारिश होगी?", "en") == "hi"


def test_voice_prefers_explicit_language():
    assert detect_language("Weather forecast request (kn audio fallback)", "kn", prefer_explicit=True) == "kn"
    assert parse_query("hello", language="kn", prefer_explicit_language=True).language == "kn"


def _fake_advisory():
    return {
        "activities": [{"activity": "Irrigation", "advice": "Check soil moisture 5–10 cm below the surface before irrigating; do not irrigate by forecast alone."}],
        "crop_plan": {"name": "Ragi / Finger millet", "best_sowing_period": "June–July", "usual_harvest_period": "October",
                      "typical_duration": "about 3–4 months", "season_status": "Select a crop to view its usual sowing season.", "regional_note": "x note here"},
        "next_10_day_windows": {"note": "These are weather-suitable days only, not a confirmation that the crop is in its correct biological stage.",
                                "sowing_or_transplanting_days": ["2026-12-07"]},
        "ui_labels": {"crop_calendar": "Crop calendar"}, "sowing_note": "", "source": "",
    }


def test_farming_advisory_offline_kannada(monkeypatch):
    async def fake(text, lang, use_free=True):
        return None, "unconfigured", None
    monkeypatch.setattr("app.services.advisory_translator.translate_text", fake)
    out = asyncio.run(translate_advisory(_fake_advisory(), "kn"))
    assert out["activities"][0]["activity"] == "ನೀರಾವರಿ"
    assert out["crop_plan"]["name"] == "ರಾಗಿ"
    assert out["ui_labels"]["crop_calendar"] == "ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್"
    assert out["translation_available"] is True
    assert out["next_10_day_windows"]["sowing_or_transplanting_days"] == ["2026-12-07"]  # dates untouched
    assert out["translation_partial"] is True  # un-dictionary'd crop text needs a provider


def test_farming_advisory_uses_provider_for_other_languages(monkeypatch):
    async def fake(text, lang, use_free=True):
        return f"[{lang}] {text}", "mymemory_free", None
    monkeypatch.setattr("app.services.advisory_translator.translate_text", fake)
    out = asyncio.run(translate_advisory(_fake_advisory(), "ta"))
    assert out["activities"][0]["activity"].startswith("[ta]")
    assert out["translation_mode"] == "mymemory_free"
    assert out["translation_available"] is True and not out.get("translation_partial")


def test_farming_advisory_unavailable(monkeypatch):
    async def fake(text, lang, use_free=True):
        return None, "unconfigured", None
    monkeypatch.setattr("app.services.advisory_translator.translate_text", fake)
    out = asyncio.run(translate_advisory(_fake_advisory(), "ta"))
    assert out["translation_available"] is False


def test_mymemory_chunking():
    chunks = language_providers._split_for_mymemory("One. " * 200)
    assert all(len(c.encode("utf-8")) <= 450 for c in chunks) and len(chunks) > 1


def test_hindi_local_alerts_have_an_offline_translation():
    headline, detail = translate_local_alert(
        "Routine weather conditions",
        "No severe threshold was crossed in the current sample for Bengaluru. Continue checking updated forecasts.",
        "hi",
        "Bengaluru",
    )
    assert "मौसम" in headline
    assert "Bengaluru" in detail
    assert "आधिकारिक" in local_alert_notice("hi")
    assert local_severity_label("low", "hi") == "कम"


def test_chat_endpoint_replies_in_kannada_for_kannada_prompt(client, monkeypatch):
    async def no_remote_translation(text, language):
        return None, "service unavailable"
    monkeypatch.setattr(language_providers, "_translate_mymemory", no_remote_translation)
    r = client.post("/api/v1/chat", json={"query": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಹವಾಮಾನ ಹೇಗಿದೆ?", "language": "en", "location": "Bengaluru"})
    assert r.status_code == 200
    body = r.json()
    assert body["detected_language"] == "kn"
    assert any("\u0c80" <= ch <= "\u0cff" for ch in body["localized_answer"])
    r2 = client.post("/api/v1/chat", json={"query": "What is the weather in Bengaluru today?", "language": "kn", "location": "Bengaluru"})
    assert r2.json()["detected_language"] == "en"


def test_chat_endpoint_replies_in_hindi_for_hindi_prompt(client, monkeypatch):
    async def no_remote_translation(text, language):
        return None, "service unavailable"
    monkeypatch.setattr(language_providers, "_translate_mymemory", no_remote_translation)
    response = client.post(
        "/api/v1/chat",
        json={"query": "बेंगलुरु में आज मौसम कैसा है?", "language": "en", "location": "Bengaluru"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["detected_language"] == "hi"
    assert any("\u0900" <= ch <= "\u097f" for ch in body["localized_answer"])
    assert body["translation_mode"] == "offline_local"


@pytest.mark.parametrize(
    ("query", "expected_language", "provider_reply"),
    [
        ("बेंगलुरु में आज मौसम कैसा है?", "hi", "बेंगलुरु में मौसम साफ़ है।"),
        ("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಹವಾಮಾನ ಹೇಗಿದೆ?", "kn", "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಹವಾಮಾನ ಸ್ಪಷ್ಟವಾಗಿದೆ."),
    ],
)
def test_chat_endpoint_uses_free_translation_for_hindi_and_kannada(
    client, monkeypatch, query, expected_language, provider_reply
):
    calls = []

    async def fake_mymemory(text, target_language):
        calls.append((text, target_language))
        return provider_reply, None

    language_providers._TRANSLATION_CACHE.clear()
    monkeypatch.setattr(language_providers, "_translate_mymemory", fake_mymemory)
    response = client.post(
        "/api/v1/chat",
        json={"query": query, "language": "en", "location": "Bengaluru"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["detected_language"] == expected_language
    assert body["localized_answer"] == provider_reply
    assert body["translation_mode"] == "mymemory_free"
    assert calls and calls[0][1] == expected_language


def test_sarvam_translation_uses_conversational_indic_model(monkeypatch):
    from types import SimpleNamespace

    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"translated_text": "ನಾಳೆ ಮಳೆಯಾಗುವ ಸಾಧ್ಯತೆ ಇದೆ."}

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, *, headers, json):
            captured.update(url=url, headers=headers, payload=json)
            return FakeResponse()

    monkeypatch.setattr(
        "app.services.language_providers.get_settings",
        lambda: SimpleNamespace(sarvam_api_key="test-key", http_timeout_seconds=8.0),
    )
    monkeypatch.setattr("app.services.language_providers.httpx.AsyncClient", FakeClient)
    translated, error = asyncio.run(
        language_providers._translate_sarvam("Rain is possible tomorrow.", "kn")
    )

    assert error is None
    assert translated == "ನಾಳೆ ಮಳೆಯಾಗುವ ಸಾಧ್ಯತೆ ಇದೆ."
    assert captured["url"].endswith("/translate")
    assert captured["headers"]["api-subscription-key"] == "test-key"
    assert captured["payload"]["model"] == "mayura:v1"
    assert captured["payload"]["mode"] == "modern-colloquial"
    assert "enable_preprocessing" not in captured["payload"]


def test_explicit_city_in_chat_overrides_dashboard_default_location():
    parsed = parse_query(
        "What weather alerts are active in Mysuru?",
        location="Bengaluru",
        language="en",
    )
    assert parsed.location_hint == "Mysuru"


def test_kannada_city_alert_request_uses_named_location():
    parsed = parse_query(
        "ಮೈಸೂರಿನಲ್ಲಿ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆಗಳಿವೆಯೇ?",
        location="Bengaluru",
        language="en",
    )
    assert parsed.location_hint == "Mysuru"
    assert parsed.language == "kn"
