"""Shared WeatherGPT chat orchestration across Tier 2 and Tier 3."""

from __future__ import annotations

import logging
import time
from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import QueryLog
from app.schemas import ChatResponse, RoleType
from app.services.coastal_alerts import get_coastal_alerts_for_location
from app.services.offline_coastal_translations import translate_coastal_alert
from app.services.confidence import compute_confidence
from app.services.drafter import (
    build_deterministic_grounded_answer,
    build_personal_alert,
    build_role_card,
    draft_response,
)
from app.services.geocoder import geocode_location
from app.services.query_parser import parse_query
from app.services.language_providers import translate_text, TRANSLATION_UNAVAILABLE
from app.services.localization import render_offline_chat
from app.services.rag import retrieve_bulletins
from app.services.validator import validate_and_ground_response
from app.services.weather_fetcher import fetch_marine_conditions, fetch_normalized_weather

logger = logging.getLogger(__name__)


def _contextualize_follow_up(query: str, history: list[dict] | None) -> str:
    """Attach the last user topic to short referential follow-ups for intent matching."""
    current = (query or "").strip()
    words = current.split()
    if len(words) > 7 or not history:
        return current
    follow_up_markers = (
        "what about", "how about", "and tomorrow", "and today", "there",
        "that", "it", "same", "also", "then", "what if", "will it",
    )
    lowered = current.casefold()
    if not any(marker in lowered for marker in follow_up_markers):
        return current
    explicit_topics = (
        "weather", "rain", "rainfall", "temperature", "temp", "wind", "humidity",
        "aqi", "air quality", "pollution", "forecast", "alert", "warning",
        "sea", "coast", "fishing", "spray", "crop", "farming", "irrigation",
        "मौसम", "बारिश", "हवा", "ತಾಪಮಾನ", "ಮಳೆ", "ಗಾಳಿ",
    )
    if any(topic in lowered for topic in explicit_topics):
        return current
    previous_user = next(
        (str(item.get("content", "")).strip() for item in reversed(history)
         if item.get("role") == "user" and str(item.get("content", "")).strip()),
        "",
    )
    if not previous_user:
        return current
    return f"{previous_user}. Follow-up question: {current}"


async def run_chat_pipeline(
    db: Session,
    query: str,
    location: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    role: Optional[RoleType] = None,
    language: Optional[str] = None,
    endpoint_label: str = "chat",
    log_query: bool = True,
    prefer_explicit_language: bool = False,
    history: Optional[list[dict]] = None,
) -> tuple[ChatResponse, Optional[str]]:
    """Execute full Tier 2 -> Tier 3 WeatherGPT pipeline and return (ChatResponse, nmt_error)."""
    t0 = time.perf_counter()

    contextual_query = _contextualize_follow_up(query, history)
    parsed = parse_query(
        query=query, location=location, role=role, language=language,
        prefer_explicit_language=prefer_explicit_language,
    )
    geo = await geocode_location(location=parsed.location_hint, lat=lat, lon=lon)

    weather = await fetch_normalized_weather(geo, db=db)
    coastal = get_coastal_alerts_for_location(db=db, loc=geo, role=parsed.role)
    marine_terms = ("sea", "wave", "swell", "tide", "fish", "boat", "marine", "coast", "harbour", "port")
    wants_marine = (
        coastal.is_coastal
        or parsed.role in ("fisherman", "coast_guard")
        or any(t in contextual_query.casefold() for t in marine_terms)
    )
    marine = await fetch_marine_conditions(geo.latitude, geo.longitude) if wants_marine else None
    bulletins = retrieve_bulletins(
        db=db,
        query=contextual_query,
        location_name=geo.name,
        state_ut=geo.state_ut,
        nearest_coastal_state=coastal.nearest_coastal_point.state_ut,
        role=parsed.role,
        top_k=3,
    )
    confidence = compute_confidence(weather)

    fallback_en = build_deterministic_grounded_answer(
        query=contextual_query,
        role=parsed.role,
        weather=weather,
        coastal=coastal,
        bulletins=bulletins,
        confidence=confidence,
    )
    drafted_en, drafter_mode = await draft_response(
        query=contextual_query,
        role=parsed.role,
        weather=weather,
        coastal=coastal,
        bulletins=bulletins,
        confidence=confidence,
        language=parsed.language,
        history=history,
        marine=marine,
    )

    verified_en, validation = validate_and_ground_response(
        drafted_text=drafted_en,
        fallback_grounded_text=fallback_en,
        weather=weather,
        coastal=coastal,
        bulletins=bulletins,
        confidence=confidence,
        marine=marine,
    )

    if drafter_mode != "free_grounded_responder" and not validation.corrected:
        localized = verified_en
        nmt_mode = "native_en" if parsed.language == "en" else "gemini_native"
        nmt_error = None
    else:
        localized, nmt_mode, nmt_error = await translate_text(verified_en, parsed.language)
    if not localized:
        localized = render_offline_chat(parsed.language, parsed.role, weather)
        if localized:
            nmt_mode = "offline_local"
        else:
            localized = TRANSLATION_UNAVAILABLE.get(
                parsed.language,
                "Translation is temporarily unavailable for your selected language. Please try again shortly.",
            )
            nmt_mode = "unavailable"

    # Localize bulletin cards as well as the main answer. The UI renders
    # bulletin titles directly, so translating only localized_answer left
    # Kannada/Hindi chat screens partially English.
    if parsed.language != "en":
        for alert in coastal.active_alerts:
            if parsed.language in {"hi", "kn"}:
                translated_alert = translate_coastal_alert(alert, parsed.language)
                if translated_alert:
                    alert.headline, alert.description, alert.fishermen_advisory = translated_alert
                    continue
            for field in ("headline", "description", "fishermen_advisory"):
                val = getattr(alert, field, None)
                if isinstance(val, str) and val:
                    tr, _, _ = await translate_text(val, parsed.language)
                    if tr:
                        setattr(alert, field, tr)
        role_text, _, _ = await translate_text(coastal.role_guidance, parsed.language)
        if role_text:
            coastal.role_guidance = role_text
        for bulletin in bulletins:
            for field in ("title", "snippet", "category", "severity"):
                value = getattr(bulletin, field, None)
                if isinstance(value, str) and value:
                    translated_value, _, _ = await translate_text(value, parsed.language)
                    if translated_value:
                        setattr(bulletin, field, translated_value)

    role_card = build_role_card(parsed.role, weather, coastal)
    personal_alert = build_personal_alert(parsed.role, weather, coastal)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if log_query:
        try:
            db.add(
                QueryLog(
                    endpoint=endpoint_label,
                    query_text=parsed.raw_query,
                    detected_language=parsed.language,
                    detected_role=parsed.role,
                    location_name=geo.name,
                    confidence_label=confidence.confidence_label,
                    confidence_score=confidence.confidence_score,
                    hallucination_detected=validation.hallucination_detected,
                    latency_ms=latency_ms,
                    sources_used=[s.source_name for s in weather.sources],
                )
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.debug("Skipping query log insert: %s", exc)

    resp = ChatResponse(
        answer=verified_en,
        localized_answer=localized,
        detected_language=parsed.language,
        detected_role=parsed.role,
        location_name=geo.name,
        latitude=geo.latitude,
        longitude=geo.longitude,
        weather=weather,
        coastal_alerts=coastal,
        bulletins=bulletins,
        fact_validation=validation,
        confidence=confidence,
        role_card=role_card,
        personal_alert=personal_alert,
        drafter_mode=drafter_mode,
        translation_mode=nmt_mode,
        latency_ms=latency_ms,
    )
    return resp, nmt_error
