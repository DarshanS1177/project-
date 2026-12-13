import asyncio
import pytest


def test_clean_text_for_speech_strips_urls_markdown_and_slashes():
    from app.services.speech import clean_text_for_speech

    raw = "**Rain alert**: Check [IMD](https://mausam.imd.gov.in) or https://incois.gov.in! Wind 20 km/h, 28°C, PM2.5 15 µg/m³, AQI 60 / UV 5."
    cleaned = clean_text_for_speech(raw)
    assert "https://" not in cleaned
    assert "**" not in cleaned
    assert "/" not in cleaned
    assert "kilometres per hour" in cleaned
    assert "degrees Celsius" in cleaned
    assert "IMD" in cleaned


def test_speech_endpoint_works_without_api_key_for_kannada_and_hindi(client, monkeypatch):
    calls = []

    async def fake_speech(text, language):
        calls.append((text, language))
        return b"ID3-fake-mp3-audio"

    monkeypatch.setattr("app.api.routes.synthesize_local_language_speech", fake_speech)

    r_kn = client.post(
        "/api/v1/chat/speech",
        json={"text": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಮೋಡ ಕವಿದಿದೆ.", "language": "kn"},
    )
    assert r_kn.status_code == 200
    assert r_kn.headers["content-type"] == "audio/mpeg"
    assert r_kn.content == b"ID3-fake-mp3-audio"

    r_hi = client.post(
        "/api/v1/chat/speech",
        json={"text": "नमस्ते, आज का मौसम अच्छा है।", "language": "hi"},
    )
    assert r_hi.status_code == 200
    assert r_hi.headers["content-type"] == "audio/mpeg"
    assert calls == [
        ("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಮೋಡ ಕವಿದಿದೆ.", "kn"),
        ("नमस्ते, आज का मौसम अच्छा है।", "hi"),
    ]


@pytest.mark.parametrize(
    ("language", "expected_voice"),
    [
        ("en", "en-IN-NeerjaNeural"),
        ("hi", "hi-IN-SwaraNeural"),
        ("kn", "kn-IN-SapnaNeural"),
        ("ta", "ta-IN-PallaviNeural"),
        ("te", "te-IN-ShrutiNeural"),
        ("ml", "ml-IN-SobhanaNeural"),
        ("mr", "mr-IN-AarohiNeural"),
        ("bn", "bn-IN-TanishaaNeural"),
        ("gu", "gu-IN-DhwaniNeural"),
        ("pa", "pa-IN-VaaniNeural"),
    ],
)
def test_speech_service_selects_expected_edge_tts_voice(monkeypatch, language, expected_voice):
    from app.services import speech

    captured = {}

    async def fake_edge(text, voice):
        captured["text"] = text
        captured["voice"] = voice
        return b"edge-mp3-bytes"

    monkeypatch.setattr(speech, "_synthesize_edge_tts", fake_edge)
    audio = asyncio.run(speech.synthesize_local_language_speech("Weather update 28°C", language))
    assert audio == b"edge-mp3-bytes"
    assert captured["voice"] == expected_voice
    assert "degrees Celsius" in captured["text"]


def test_speech_service_falls_back_to_gtts_when_edge_tts_fails(monkeypatch):
    from app.services import speech

    async def broken_edge(text, voice):
        raise RuntimeError("edge-tts network unavailable")

    def fake_gtts(text, lang_code):
        return f"gtts-{lang_code}".encode("utf-8")

    monkeypatch.setattr(speech, "_synthesize_edge_tts", broken_edge)
    monkeypatch.setattr(speech, "_synthesize_gtts_sync", fake_gtts)

    audio = asyncio.run(speech.synthesize_local_language_speech("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಮಳೆ", "kn"))
    assert audio == b"gtts-kn"
