"""Tests for parsing, weather normalization, RAG, validation, and confidence."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.schemas import NormalizedWeatherBundle, SourceSnapshot
from app.services.coastal_alerts import get_coastal_alerts_for_location
from app.services.confidence import compute_confidence
from app.services.drafter import build_deterministic_grounded_answer
from app.services.geocoder import GeoLocation
from app.services.query_parser import parse_query
from app.services.rag import retrieve_bulletins
from app.services.validator import validate_and_ground_response
from app.services.weather_fetcher import _build_fallback_bundle


def test_query_parser_multilingual_and_roles():
    p1 = parse_query("Can I spray pesticides in Bengaluru today?")
    assert p1.language == "en"
    assert p1.role == "farmer"
    assert p1.location_hint == "Bengaluru"

    p2 = parse_query("चेन्नई में मछुआरों के लिए समुद्र चेतावनी क्या है?", location="Chennai")
    assert p2.language == "hi"
    assert p2.role == "fisherman"
    assert p2.location_hint == "Chennai"

    p3 = parse_query("ಬೆಂಗಳೂರಿನಲ್ಲಿ ಕಚೇರಿ ಪ್ರಯಾಣಕ್ಕೆ ಛತ್ರಿ ಬೇಕೇ?")
    assert p3.language == "kn"
    assert p3.role == "commuter"
    assert p3.location_hint == "Bengaluru"

    p4 = parse_query("Coastal weather and wave alert for Mumbai commuter")
    assert p4.role == "commuter"
    assert p4.location_hint == "Mumbai"

    p5 = parse_query("Nearest coastal alert check for Coimbatore")
    assert p5.role == "general"
    assert p5.location_hint == "Coimbatore"


def test_confidence_cross_check_agreement_and_disagreement():
    now_iso = datetime.now(timezone.utc).isoformat()
    loc = GeoLocation("Bengaluru", 12.97, 77.59, "Karnataka")
    agree_bundle = _build_fallback_bundle(loc).model_copy(
        update={
            "mode": "live",
            "sources": [
                SourceSnapshot(
                    source_name="Source A",
                    source_mode="live",
                    fetched_at=now_iso,
                    freshness="fresh",
                    age_seconds=0.0,
                    temp_c=27.0,
                    wind_speed_kmh=12.0,
                    rain_probability_pct=30.0,
                    precipitation_mm=0.2,
                    condition="Partly cloudy",
                ),
                SourceSnapshot(
                    source_name="Source B",
                    source_mode="live",
                    fetched_at=now_iso,
                    freshness="fresh",
                    age_seconds=0.0,
                    temp_c=27.8,
                    wind_speed_kmh=14.0,
                    rain_probability_pct=35.0,
                    precipitation_mm=0.4,
                    condition="Partly cloudy",
                ),
            ],
        }
    )
    high_conf = compute_confidence(agree_bundle)
    assert high_conf.confidence_label == "High"
    assert high_conf.agreement_status == "agree"

    disagree_bundle = agree_bundle.model_copy(
        update={
            "sources": [
                agree_bundle.sources[0],
                agree_bundle.sources[1].model_copy(
                    update={"temp_c": 35.0, "rain_probability_pct": 85.0, "wind_speed_kmh": 32.0}
                ),
            ]
        }
    )
    low_conf = compute_confidence(disagree_bundle)
    assert low_conf.confidence_score < high_conf.confidence_score
    assert low_conf.agreement_status == "disagree"


def test_fact_validator_catches_hallucinated_numbers(db_session):
    loc = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    weather: NormalizedWeatherBundle = _build_fallback_bundle(loc)
    coastal = get_coastal_alerts_for_location(db_session, loc, role="farmer")
    bulletins = retrieve_bulletins(db_session, "pesticide spraying", "Bengaluru", "Karnataka", "Karnataka", "farmer")
    conf = compute_confidence(weather)

    bad_draft = f"In Bengaluru temperature is 49.5°C with 99% rain and 88 km/h wind."
    safe_fallback = f"In Bengaluru temperature is {weather.temp_c}°C with {weather.rain_probability_pct}% rain."
    final_text, res = validate_and_ground_response(
        drafted_text=bad_draft,
        fallback_grounded_text=safe_fallback,
        weather=weather,
        coastal=coastal,
        bulletins=bulletins,
        confidence=conf,
    )
    assert res.hallucination_detected is True
    assert res.corrected is True
    assert len(res.unsupported_claims) >= 2
    assert final_text == safe_fallback


def test_chat_rain_question_gets_a_direct_grounded_answer(db_session):
    loc = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    weather = _build_fallback_bundle(loc)
    coastal = get_coastal_alerts_for_location(db_session, loc, role="general")
    confidence = compute_confidence(weather)

    answer = build_deterministic_grounded_answer(
        "Will it rain in Bengaluru today?", "general", weather, coastal, [], confidence
    )

    assert "rain" in answer.lower()
    assert f"{weather.rain_probability_pct:g}%" in answer
    assert "umbrella" in answer.lower()


def test_mymemory_chunks_stay_within_utf8_limit():
    from app.services.language_providers import _split_for_mymemory

    chunks = _split_for_mymemory("ಮಳೆಯ ಸಾಧ್ಯತೆ ಇದೆ. " * 100)
    assert chunks
    assert all(len(chunk.encode("utf-8")) <= 450 for chunk in chunks)


def test_chat_does_not_mistake_train_for_rain(db_session):
    loc = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    weather = _build_fallback_bundle(loc)
    coastal = get_coastal_alerts_for_location(db_session, loc, role="commuter")
    confidence = compute_confidence(weather)

    answer = build_deterministic_grounded_answer(
        "Can I travel by train today?", "commuter", weather, coastal, [], confidence
    )
    assert "chance is" not in answer
    assert "rain is likely" not in answer.lower()
    assert "outdoor plans" in answer.lower() and "chance of rain" in answer.lower()


def test_chat_clarifies_unrelated_questions_instead_of_guessing(db_session):
    loc = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    weather = _build_fallback_bundle(loc)
    coastal = get_coastal_alerts_for_location(db_session, loc, role="general")
    confidence = compute_confidence(weather)

    answer = build_deterministic_grounded_answer(
        "What is the capital of France?", "general", weather, coastal, [], confidence
    )
    assert "capital of France" not in answer
    assert "I can help with weather" in answer


def test_short_chat_follow_up_keeps_previous_weather_topic():
    from app.services.orchestrator import _contextualize_follow_up

    contextual = _contextualize_follow_up(
        "What about tomorrow?",
        [{"role": "user", "content": "Will it rain in Bengaluru today?"}],
    )
    assert "Will it rain in Bengaluru today?" in contextual
    assert "What about tomorrow?" in contextual
