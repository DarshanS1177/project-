"""FastAPI routes for WeatherGPT Tiers 1-4."""

from __future__ import annotations

from datetime import datetime, timezone
import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import CoastalAlert, CoastalPoint, OfficialBulletin
from app.db.session import get_db, get_db_status
from app.schemas import (
    ChatRequest,
    ChatResponse,
    CoastalAlertResponse,
    EvaluateRequest,
    EvaluateResponse,
    HealthResponse,
    RagIngestRequest,
    RagIngestResponse,
    RoleType,
    SpeechRequest,
    WeatherEndpointResponse,
)
from app.services.cache import api_rate_limiter
from app.services.coastal_alerts import get_coastal_alerts_for_location
from app.services.confidence import OFFICIAL_DISCLAIMER, compute_confidence
from app.services.drafter import build_all_role_cards
from app.services.evaluator import run_50_question_evaluation
from app.services.geocoder import geocode_location
from app.services.orchestrator import run_chat_pipeline
from app.services.rag import ingest_bulletins
from app.services.weather_fetcher import fetch_normalized_weather
from app.services.spatial_weather import get_weather_grid, build_farming_advisory
from app.services.language_providers import translate_text
from app.services.advisory_translator import translate_advisory
from app.services.offline_alert_translations import (
    local_alert_notice,
    local_severity_label,
    translate_local_alert,
)
from app.services.offline_coastal_translations import translate_coastal_alert
from app.services.speech import SpeechProviderError, synthesize_local_language_speech

router = APIRouter()


def _enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "local"
    if not api_rate_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please retry shortly.")


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Service, database, pgvector, coastal dataset, and integration status check."""
    settings = get_settings()
    db_status = get_db_status()
    points_count = db.execute(select(func.count(CoastalPoint.id))).scalar() or 0
    alerts_count = (
        db.execute(
            select(func.count(CoastalAlert.id)).where(CoastalAlert.is_active.is_(True))
        ).scalar()
        or 0
    )
    bulletins_count = (
        db.execute(
            select(func.count(OfficialBulletin.id)).where(OfficialBulletin.is_active.is_(True))
        ).scalar()
        or 0
    )
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        database_backend=str(db_status["backend"]),
        pgvector_enabled=bool(db_status["pgvector_enabled"]),
        coastal_points_count=int(points_count),
        active_coastal_alerts_count=int(alerts_count),
        bulletins_count=int(bulletins_count),
        translation_provider=(
            "Sarvam Mayura/Translate + curated offline phrases + MyMemory fallback"
            if settings.sarvam_api_key
            else "Curated offline phrases + MyMemory free fallback (Sarvam optional)"
        ),
        chat_mode="gemini-2.5-flash" if settings.gemini_api_key else "free_grounded_responder",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/api/v1/weather", response_model=WeatherEndpointResponse, tags=["Weather & AQI"])
async def get_weather(
    request: Request,
    location: Optional[str] = Query(default=None, description="City or coastal location name"),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    role: RoleType = Query(default="general"),
    db: Session = Depends(get_db),
) -> WeatherEndpointResponse:
    """Return normalized live/10-day weather, AQI, multi-source confidence, role cards, and coastal summary."""
    _enforce_rate_limit(request)
    geo = await geocode_location(location=location, lat=lat, lon=lon)
    weather = await fetch_normalized_weather(geo, db=db)
    confidence = compute_confidence(weather)
    coastal = get_coastal_alerts_for_location(db=db, loc=geo, role=role)
    cards = build_all_role_cards(weather, coastal)
    return WeatherEndpointResponse(
        weather=weather,
        confidence_label=confidence.confidence_label,
        confidence_score=confidence.confidence_score,
        agreement_status=confidence.agreement_status,
        cards=cards,
        coastal_summary=coastal,
        disclaimer=OFFICIAL_DISCLAIMER,
    )



@router.get("/api/v1/weather/map-grid", tags=["Weather Map"])
async def weather_map_grid(
    request: Request,
    location: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    cell_km: int = Query(default=100, ge=100, le=200),
):
    """Return a 5x5 grid of model forecast samples around the selected location."""
    _enforce_rate_limit(request)
    geo = await geocode_location(location=location, lat=lat, lon=lon)
    return await get_weather_grid(geo, cell_km)


@router.get("/api/v1/farming/advisory", tags=["Farming Advisory"])
async def farming_advisory(
    request: Request,
    location: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    crop: str = Query(default="unspecified", max_length=80),
    language: str = Query(default="en", max_length=16),
    db: Session = Depends(get_db),
):
    """Generate cautious, forecast-grounded farming activity guidance in the selected language."""
    _enforce_rate_limit(request)
    geo = await geocode_location(location=location, lat=lat, lon=lon)
    weather = await fetch_normalized_weather(geo, db=db)
    advisory = build_farming_advisory(weather, crop)
    advisory = await translate_advisory(advisory, language)
    return advisory


@router.get("/api/v1/alerts/local", tags=["Local Weather Alerts"])
async def local_weather_alerts(
    request: Request,
    location: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    language: str = Query(default="en", max_length=16),
    db: Session = Depends(get_db),
):
    """Create transparent forecast-threshold indicators; these are not official warnings or news."""
    _enforce_rate_limit(request)
    try:
        geo = await geocode_location(location=location, lat=lat, lon=lon)
        weather = await fetch_normalized_weather(geo, db=db)
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception("Local weather alerts failed for location=%r", location)
        raise HTTPException(status_code=502, detail="Weather data could not be retrieved for this location. Check the backend weather-provider connection and try again.") from exc
    candidates = []
    if weather.rain_probability_pct >= 60:
        candidates.append(("Rainfall watch", f"Rain probability is {weather.rain_probability_pct}% with {weather.precipitation_mm} mm current precipitation.", "high" if weather.rain_probability_pct >= 80 else "moderate"))
    if weather.wind_speed_kmh >= 35:
        candidates.append(("Strong wind watch", f"Wind speed is {weather.wind_speed_kmh} km/h. Secure loose outdoor objects and check local guidance.", "high" if weather.wind_speed_kmh >= 50 else "moderate"))
    if weather.temp_c >= 38:
        candidates.append(("High temperature watch", f"Temperature is {weather.temp_c}°C. Limit prolonged midday exposure and stay hydrated.", "moderate"))
    if not candidates:
        candidates.append(("Routine weather conditions", f"No severe threshold was crossed in the current sample for {weather.location_name}. Continue checking updated forecasts.", "low"))
    results=[]
    for headline, detail, severity in candidates:
        offline_translation = translate_local_alert(headline, detail, language, weather.location_name)
        if offline_translation:
            translated_headline, translated_detail = offline_translation
            mode_h = "offline_local"
        else:
            translated_headline, mode_h, _ = await translate_text(headline, language)
            translated_detail, mode_d, _ = await translate_text(detail, language)
        results.append({"headline":translated_headline or (headline if language.split("-")[0].lower()=="en" else ""),
                        "detail":translated_detail or (detail if language.split("-")[0].lower()=="en" else ""),
                        "severity":severity,"source":"WeatherGPT forecast-threshold indicator","source_mode":weather.mode,
                        "severity_label": (local_severity_label(severity, language) if language.split("-")[0].lower() in ("en", "hi", "kn") else ((await translate_text(severity, language))[0] or local_severity_label(severity, language))),
                        "translation_mode":mode_h if translated_headline else "unavailable",
                        "translation_available":bool(translated_headline) or language.split("-")[0].lower()=="en",
                        "location":weather.location_name,"issued_at":weather.fetched_at})
    notice = "These are forecast-derived indicators, not official IMD/NDMA warnings or news reports. Follow official local advisories."
    translated_notice = local_alert_notice(language)
    if translated_notice:
        notice_mode = "offline_local"
    else:
        translated_notice, notice_mode, _ = await translate_text(notice, language)
    return {"location":weather.location_name,"alerts":results,"language":language,
            "notice":translated_notice or (notice if language.split("-")[0].lower()=="en" else ""),
            "translation_mode":notice_mode if translated_notice else "unavailable",
            "translation_available":bool(translated_notice) or language.split("-")[0].lower()=="en"}

@router.get("/api/v1/alerts/coastal", response_model=CoastalAlertResponse, tags=["Coastal Alerts"])
async def get_coastal_alerts(
    request: Request,
    location: Optional[str] = Query(default=None, description="Any Indian city, coastal town, or UT"),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    role: RoleType = Query(default="general"),
    threshold_km: Optional[float] = Query(default=None, ge=1.0, le=500.0),
    state: Optional[str] = Query(default=None, description="Optional coastal state/UT filter"),
    language: str = Query(default="en", max_length=16),
    db: Session = Depends(get_db),
) -> CoastalAlertResponse:
    """Compute coastal warnings and translate user-facing text into the selected language."""
    _enforce_rate_limit(request)
    geo = await geocode_location(location=location, lat=lat, lon=lon)
    result = get_coastal_alerts_for_location(
        db=db,
        loc=geo,
        role=role,
        threshold_km=threshold_km,
        state_filter=state,
    )
    if language.split("-")[0].lower() != "en":
        code = language.split("-")[0].lower()
        if code in {"hi", "kn"}:
            for alert in result.active_alerts:
                translated_alert = translate_coastal_alert(alert, code)
                if translated_alert:
                    alert.headline, alert.description, alert.fishermen_advisory = translated_alert
            # The page also displays the role guidance and disclaimer; translate
            # these fields instead of leaving English text mixed into Kannada/Hindi.
            role_text, _, _ = await translate_text(result.role_guidance, code)
            disclaimer_text, _, _ = await translate_text(result.disclaimer, code)
            if role_text:
                result.role_guidance = role_text
            elif code == "kn":
                result.role_guidance = "ಸ್ಥಳೀಯ ಕರಾವಳಿ ಎಚ್ಚರಿಕೆಗಳು ಮತ್ತು ಬಂದರು ಅಧಿಕಾರಿಗಳ ಇತ್ತೀಚಿನ ಸೂಚನೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ."
            else:
                result.role_guidance = "स्थानीय तटीय चेतावनियाँ और बंदरगाह अधिकारियों के नवीनतम निर्देश जाँचें।"
            if disclaimer_text:
                result.disclaimer = disclaimer_text
            elif code == "kn":
                result.disclaimer = "ಇದು ಅಧಿಕೃತ ಎಚ್ಚರಿಕೆ ಸೇವೆಯಲ್ಲ. ಸುರಕ್ಷತಾ ನಿರ್ಧಾರಗಳಿಗೆ IMD ಮತ್ತು INCOIS ಸೂಚನೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ."
            else:
                result.disclaimer = "यह आधिकारिक चेतावनी सेवा नहीं है। सुरक्षा निर्णयों के लिए IMD और INCOIS की सूचना देखें।"
        else:
            async def translated(value: str) -> str:
                text_value, _, _ = await translate_text(value, language)
                return text_value or value
            for alert in result.active_alerts:
                alert.headline, alert.description, alert.fishermen_advisory = await asyncio.gather(
                    translated(alert.headline), translated(alert.description), translated(alert.fishermen_advisory)
                )
            result.role_guidance = await translated(result.role_guidance)
            result.disclaimer = await translated(result.disclaimer)
    return result


@router.post("/api/v1/chat", response_model=ChatResponse, tags=["AI Chatbot"])
async def chat_endpoint(
    request: Request,
    body: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Role-aware, source-grounded, fact-validated weather chatbot with coastal intelligence."""
    _enforce_rate_limit(request)
    chat_resp, _ = await run_chat_pipeline(
        db=db,
        query=body.query,
        location=body.location,
        lat=body.lat,
        lon=body.lon,
        role=body.role,
        language=body.language,
        history=[turn.model_dump() for turn in body.history],
        endpoint_label="chat",
        log_query=True,
    )
    return chat_resp


@router.post("/api/v1/chat/speech", tags=["AI Chatbot"])
async def chat_speech_endpoint(
    request: Request,
    body: SpeechRequest,
) -> Response:
    """Turn the localized chat reply into a native Indian-language neural voice."""
    _enforce_rate_limit(request)
    try:
        audio = await synthesize_local_language_speech(body.text, body.language)
    except SpeechProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/api/v1/rag/ingest", response_model=RagIngestResponse, tags=["RAG"])
def rag_ingest_endpoint(
    request: Request,
    body: RagIngestRequest,
    db: Session = Depends(get_db),
) -> RagIngestResponse:
    """Ingest or update official weather/cyclone/marine bulletins into PostgreSQL RAG store."""
    _enforce_rate_limit(request)
    res = ingest_bulletins(db=db, items=body.bulletins)
    return RagIngestResponse(**res)


@router.post("/api/v1/evaluate", response_model=EvaluateResponse, tags=["Evaluation"])
async def evaluate_endpoint(
    request: Request,
    body: EvaluateRequest,
    db: Session = Depends(get_db),
) -> EvaluateResponse:
    """Run the 50-question WeatherGPT evaluation suite and optionally save reports."""
    _enforce_rate_limit(request)
    return await run_50_question_evaluation(
        db=db,
        max_questions=body.max_questions,
        save_reports=body.save_reports,
    )
