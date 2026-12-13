"""Tests for Gemini 2.5 Flash grounding, RAG context, and native multilingual responses."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.coastal_alerts import get_coastal_alerts_for_location
from app.services.confidence import compute_confidence
from app.services.drafter import _build_gemini_system_prompt
from app.services.geocoder import GeoLocation
from app.services.rag import retrieve_bulletins
from app.services.weather_fetcher import _build_fallback_bundle


def test_gemini_system_prompt_contains_grounding_and_official_links(db_session):
    loc = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    weather = _build_fallback_bundle(loc)
    coastal = get_coastal_alerts_for_location(db_session, loc, role="farmer")
    bulletins = retrieve_bulletins(db_session, "pesticide spraying", "Bengaluru", "Karnataka", "Karnataka", "farmer")
    confidence = compute_confidence(weather)

    prompt = _build_gemini_system_prompt(
        role="farmer",
        language="kn",
        weather=weather,
        coastal=coastal,
        bulletins=bulletins,
        confidence=confidence,
        marine={"wave_height_m": 1.2, "wave_direction_deg": 240, "wave_period_s": 7.5, "swell_wave_height_m": 0.9, "swell_wave_period_s": 8.0},
    )

    assert "Kannada" in prompt
    assert "farmer" in prompt
    assert "Bengaluru" in prompt
    assert "https://icar.org.in" in prompt
    assert "https://kvk.icar.gov.in" in prompt
    assert "https://soilhealth.dac.gov.in" in prompt
    assert "https://incois.gov.in" in prompt
    assert "https://ndma.gov.in" in prompt
    assert "https://cpcb.nic.in" in prompt
    assert "wave height 1.2 m" in prompt


def test_chat_pipeline_uses_gemini_native_response_for_kannada_and_hindi(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.drafter.get_settings",
        lambda: SimpleNamespace(gemini_api_key="fake-gemini-key", gemini_model="gemini-2.5-flash"),
    )

    def fake_gemini(api_key, model_name, system_prompt, query, history=None):
        assert api_key == "fake-gemini-key"
        assert model_name == "gemini-2.5-flash"
        if "Kannada" in system_prompt:
            return "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಹವಾಮಾನ ತಂಪಾಗಿದೆ. ಮಳೆ ಸಾಧ್ಯತೆ ಕಡಿಮೆ ಇದೆ."
        return "बेंगलुरु में मौसम सुहावना है और बारिश की संभावना कम है।"

    monkeypatch.setattr("app.services.drafter._call_gemini_sync", fake_gemini)

    r_kn = client.post(
        "/api/v1/chat",
        json={"query": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಇಂದು ಹವಾಮಾನ ಹೇಗಿದೆ?", "location": "Bengaluru", "language": "kn"},
    )
    assert r_kn.status_code == 200
    d_kn = r_kn.json()
    assert d_kn["drafter_mode"] == "gemini-2.5-flash"
    assert d_kn["translation_mode"] == "gemini_native"
    assert "ಬೆಂಗಳೂರಿನಲ್ಲಿ" in d_kn["localized_answer"]

    r_hi = client.post(
        "/api/v1/chat",
        json={"query": "बेंगलुरु में आज मौसम कैसा है?", "location": "Bengaluru", "language": "hi"},
    )
    assert r_hi.status_code == 200
    d_hi = r_hi.json()
    assert d_hi["drafter_mode"] == "gemini-2.5-flash"
    assert d_hi["translation_mode"] == "gemini_native"
    assert "बेंगलुरु" in d_hi["localized_answer"]
