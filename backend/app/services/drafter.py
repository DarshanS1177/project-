"""Tier 3 Role-Aware Response Drafter (Optional LLM with strictly grounded deterministic fallback)."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "ml": "Malayalam (മലയാളം)",
    "mr": "Marathi (मराठी)",
    "bn": "Bengali (বাংলা)",
    "gu": "Gujarati (ગુજરાતી)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
}

OFFICIAL_INDIAN_REFERENCES = """Official Indian Reference Portals:
- ICAR (Indian Council of Agricultural Research): https://icar.org.in
- IMD Agromet & Weather: https://imdagrimet.gov.in | https://mausam.imd.gov.in
- KVK (Krishi Vigyan Kendra): https://kvk.icar.gov.in
- mKisan Farmer Portal: https://mkisan.gov.in
- Soil Health Card: https://soilhealth.dac.gov.in
- INCOIS (Indian National Centre for Ocean Information Services): https://incois.gov.in
- NDMA (National Disaster Management Authority): https://ndma.gov.in
- CPCB (Central Pollution Control Board): https://cpcb.nic.in"""


from app.schemas import (
    CoastalAlertResponse,
    ConfidenceAttribution,
    NormalizedWeatherBundle,
    RagBulletinHit,
    RoleGuidanceCard,
    RoleType,
)


def build_role_card(
    role: RoleType,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
) -> RoleGuidanceCard:
    """Create actionable, source-grounded guidance card for a specific user role."""
    if role == "coast_guard":
        role = "fisherman"  # Reuse marine-safety logic; Coast Guard view is a role preset, not an official operational feed.
    rain = weather.rain_probability_pct
    wind = weather.wind_speed_kmh
    temp = weather.temp_c
    aqi = weather.aqi
    top_alert = coastal.active_alerts[0] if coastal.active_alerts else None

    if role == "farmer":
        if rain >= 50 or wind >= 18:
            return RoleGuidanceCard(
                role="farmer",
                title="Farming & Spraying Advisory",
                action="Delay pesticide/fertilizer spraying and ensure field drainage channels are clear.",
                reason=f"Rain probability is {rain}% with wind at {wind} km/h ({weather.condition}).",
                urgency="caution" if rain < 75 else "high",
            )
        if temp >= 36:
            return RoleGuidanceCard(
                role="farmer",
                title="Irrigation & Heat Care",
                action="Irrigate crops during early morning or evening to minimize evaporation loss.",
                reason=f"Temperature is {temp}°C with {weather.humidity_pct}% humidity.",
                urgency="caution",
            )
        return RoleGuidanceCard(
            role="farmer",
            title="Field Work Window",
            action="Conditions are suitable for routine spraying and field work; re-check before afternoon gusts.",
            reason=f"Rain probability is {rain}%, wind is {wind} km/h, and temp is {temp}°C.",
            urgency="normal",
        )

    if role == "fisherman":
        if coastal.is_coastal and top_alert and top_alert.severity in ("Orange", "Red"):
            return RoleGuidanceCard(
                role="fisherman",
                title="Marine Departure Warning",
                action=f"Avoid deep-sea fishing near {coastal.nearest_coastal_point.name}; {top_alert.fishermen_advisory}",
                reason=f"{top_alert.severity} alert active ({top_alert.headline}).",
                urgency="high",
            )
        if coastal.is_coastal or wind >= 25:
            return RoleGuidanceCard(
                role="fisherman",
                title="Coastal Marine Caution",
                action=f"Monitor IMD/INCOIS harbour flags near {coastal.nearest_coastal_point.name} ({coastal.nearest_coastal_point.sea_basin}).",
                reason=f"Surface wind is {wind} km/h; nearest coast is {coastal.nearest_coastal_point.distance_km} km away.",
                urgency="caution",
            )
        return RoleGuidanceCard(
            role="fisherman",
            title="Inland Marine Reference",
            action=f"Nearest coast is {coastal.nearest_coastal_point.name} ({coastal.nearest_coastal_point.distance_km} km {coastal.nearest_coastal_point.bearing_compass}).",
            reason=f"Check {coastal.nearest_coastal_point.state_ut} harbour warnings before coastal travel.",
            urgency="normal",
        )

    if role == "commuter":
        if rain >= 50:
            return RoleGuidanceCard(
                role="commuter",
                title="Rain Commute Advisory",
                action="Carry a raincoat or umbrella, allow extra travel time, and avoid waterlogged underpasses.",
                reason=f"Rain chance is {rain}% ({weather.condition}) with {weather.precipitation_mm} mm precipitation.",
                urgency="caution",
            )
        if aqi >= 151:
            return RoleGuidanceCard(
                role="commuter",
                title="Air Quality Commute Care",
                action="Wear an N95 mask during outdoor transit and keep vehicle vents on recirculate.",
                reason=f"US AQI is {aqi} ({weather.aqi_category}, PM2.5 {weather.pm25} µg/m³).",
                urgency="caution",
            )
        return RoleGuidanceCard(
            role="commuter",
            title="Smooth Travel Outlook",
            action="Normal commute conditions; carry water and check evening rain updates.",
            reason=f"Temp {temp}°C, wind {wind} km/h, rain chance {rain}%, AQI {aqi}.",
            urgency="normal",
        )

    if role == "student":
        if aqi >= 151:
            return RoleGuidanceCard(
                role="student",
                title="Campus & Outdoor Sports Alert",
                action="Move vigorous outdoor sports indoors and wear a mask during morning commute.",
                reason=f"AQI is {aqi} ({weather.aqi_category}).",
                urgency="caution",
            )
        if rain >= 50:
            return RoleGuidanceCard(
                role="student",
                title="School/College Rain Prep",
                action="Pack waterproof bag covers and an umbrella for campus travel.",
                reason=f"Rain probability is {rain}% at {temp}°C.",
                urgency="caution",
            )
        return RoleGuidanceCard(
            role="student",
            title="Campus Weather Check",
            action="Safe for regular classes and outdoor campus activities; stay hydrated.",
            reason=f"{weather.condition}, {temp}°C, AQI {aqi} ({weather.aqi_category}).",
            urgency="normal",
        )

    # general
    if aqi >= 151 or rain >= 60 or (coastal.is_coastal and top_alert and top_alert.severity in ("Orange", "Red")):
        return RoleGuidanceCard(
            role="general",
            title="Weather & Safety Summary",
            action="Plan errands indoors during peak rain/poor-AQI hours and monitor local alerts.",
            reason=f"{weather.condition}, {temp}°C, rain chance {rain}%, AQI {aqi}.",
            urgency="caution",
        )
    return RoleGuidanceCard(
        role="general",
        title="Daily Weather Summary",
        action="Favourable weather for routine outdoor plans; stay hydrated.",
        reason=f"{weather.condition}, {temp}°C, wind {wind} km/h, AQI {aqi} ({weather.aqi_category}).",
        urgency="normal",
    )


def build_all_role_cards(
    weather: NormalizedWeatherBundle, coastal: CoastalAlertResponse
) -> list[RoleGuidanceCard]:
    return [
        build_role_card(r, weather, coastal)
        for r in ("farmer", "commuter", "fisherman", "student", "general")
    ]


def build_personal_alert(
    role: RoleType,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
) -> Optional[str]:
    """Convert technical weather/coastal warnings into a concise personal alert if thresholds trigger."""
    alerts: list[str] = []
    top_coastal = coastal.active_alerts[0] if coastal.active_alerts else None
    if coastal.is_coastal and top_coastal and top_coastal.severity in ("Orange", "Red", "Yellow"):
        alerts.append(
            f"{top_coastal.severity} Coastal Alert ({coastal.nearest_coastal_point.name}): {top_coastal.headline}."
        )
    if weather.rain_probability_pct >= 65:
        alerts.append(f"High rain probability ({weather.rain_probability_pct}%) at {weather.location_name}.")
    if weather.wind_speed_kmh >= 35:
        alerts.append(f"Strong winds ({weather.wind_speed_kmh} km/h) expected.")
    if weather.aqi >= 151:
        alerts.append(f"Poor air quality alert: AQI {weather.aqi} ({weather.aqi_category}).")

    if not alerts:
        return None
    card = build_role_card(role, weather, coastal)
    return f"PERSONAL ALERT [{role.upper()}]: {' '.join(alerts)} Action: {card.action}"


def _has_topic(question: str, terms: tuple[str, ...]) -> bool:
    """Match complete Latin words/phrases so e.g. 'train' never matches 'rain'."""
    for term in terms:
        if re.search(r"[a-z]", term, re.IGNORECASE):
            if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", question, re.IGNORECASE):
                return True
        elif term in question:
            return True
    return False


def build_deterministic_grounded_answer(
    query: str,
    role: RoleType,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
    bulletins: list[RagBulletinHit],
    confidence: ConfidenceAttribution,
) -> str:
    """Answer common weather questions directly, in short everyday language."""
    question = query.casefold()
    place = weather.location_name
    daily = weather.daily_10_day

    # Role-first responses: answer the user's operational question rather than
    # falling through to the same generic weather summary for every persona.
    if role == "farmer":
        card = build_role_card("farmer", weather, coastal)
        rain = weather.rain_probability_pct
        next_rain = max((d.rain_probability_pct for d in daily[:3]), default=rain)
        return (
            f"Farming advisory for {place}: {card.action} "
            f"Current conditions: {weather.temp_c:g}°C, {weather.condition.lower()}, "
            f"rain chance {rain:g}%, wind {weather.wind_speed_kmh:g} km/h, "
            f"humidity {weather.humidity_pct:g}%. "
            f"Highest rain probability in the next 3 forecast days is {next_rain:g}%. "
            f"Check soil moisture and local agriculture-department guidance before applying inputs."
        )

    if role == "fisherman":
        nearest = coastal.nearest_coastal_point
        if coastal.active_alerts:
            a = coastal.active_alerts[0]
            wave_text = f"reported wave height {a.wave_height_m:g} m" if a.wave_height_m is not None else "wave height not supplied in the bulletin"
            wind_text = f"wind gusts up to {a.wind_gust_kmh:g} km/h" if a.wind_gust_kmh is not None else "gust data not supplied"
            return (
                f"Fishing and marine conditions for {place}: nearest coastal reference is "
                f"{nearest.name}, {nearest.state_ut}, about {nearest.distance_km:g} km away. "
                f"{a.severity} bulletin: {a.headline}. {wave_text}; {wind_text}. "
                f"Advisory: {a.fishermen_advisory} Check the latest harbour signal and IMD/INCOIS bulletin before departure."
            )
        return (
            f"Fishing and marine conditions for {place}: nearest coastal reference is {nearest.name}, "
            f"{nearest.state_ut}, about {nearest.distance_km:g} km away. "
            f"The local bulletin dataset has no active alert for this area. "
            f"Live tide height/current and offshore wave observations are not available in this response; "
            f"check harbour signals and official IMD/INCOIS marine forecasts before departure."
        )

    if role == "coast_guard":
        nearest = coastal.nearest_coastal_point
        if coastal.active_alerts:
            a = coastal.active_alerts[0]
            wave = f"{a.wave_height_m:g} m" if a.wave_height_m is not None else "not reported"
            gust = f"{a.wind_gust_kmh:g} km/h" if a.wind_gust_kmh is not None else "not reported"
            return (
                f"Coastal situation for {place}: nearest monitored reference is {nearest.name}, "
                f"{nearest.state_ut} ({nearest.distance_km:g} km). Alert level {a.severity}: "
                f"{a.headline}. Wave height: {wave}; wind gust: {gust}. "
                f"Operational note: {a.description} Verify current official IMD/INCOIS bulletins and agency procedures; "
                f"this application is decision support, not an operational command feed."
            )
        return (
            f"Coastal situation for {place}: nearest monitored reference is {nearest.name}, "
            f"{nearest.state_ut} ({nearest.distance_km:g} km). No active bulletin is present in the local dataset. "
            f"Live tide gauge and wave-buoy readings are not supplied here. Confirm with official coastal monitoring feeds."
        )
    forecast_words = ("forecast", "next day", "next few", "next week", "next 10 days", "next 7 days", "tomorrow", "week ahead", "coming days")
    rain_words = ("rain", "rainfall", "shower", "umbrella", "precipitation", "ಮಳೆ", "बारिश", "मழை", "மழை")
    temperature_words = ("temperature", "temp", "hot", "cold", "குளிர்", "வெப்பம்", "तापमान", "गरम", "ಚಳಿ", "ತಾಪಮಾನ")
    wind_words = ("wind", "gust", "ಗಾಳಿ", "हवा", "காற்று", "గాలి")
    aqi_words = ("aqi", "air quality", "pollution", "pm2.5", "pm10")
    humidity_words = ("humidity", "humid", "ஈரப்பதம்", "आर्द्रता", "ತೇವಾಂಶ")
    source_words = ("source", "reference", "bulletin", "official", "where did", "data from")
    warning_words = ("alert", "warning", "danger", "cyclone", "storm", "flood", "ಚಂಡಮಾರುತ", "चेतावनी", "புயல்")
    marine_words = ("sea", "coast", "coastal", "beach", "wave", "fishing", "boat", "marine", "கடல்", "समुद्र", "ಕರಾವಳಿ")

    if _has_topic(question, source_words):
        if bulletins:
            bulletin = bulletins[0]
            return f"The latest reference for {place} is {bulletin.title}, from {bulletin.source}. It was retrieved with the current weather records; check the source bulletin for its full details."
        source_names = ", ".join(dict.fromkeys(source.source_name for source in weather.sources))
        return f"The current weather for {place} comes from {source_names or 'the weather service'}. The latest reading is marked {weather.freshness}."

    if _has_topic(question, forecast_words) and daily:
        if "tomorrow" in question or "next day" in question:
            days = daily[1:2] or daily[:1]
        else:
            days = daily[:3]
        lines = [
            f"{day.date}: {day.condition.lower()}, {day.temp_min_c:g} to {day.temp_max_c:g}°C, rain chance {day.rain_probability_pct:g}%."
            for day in days
        ]
        return " ".join(lines) + f" This forecast was last updated {weather.fetched_at}."

    if _has_topic(question, rain_words):
        chance = weather.rain_probability_pct
        outlook = "Rain is likely" if chance >= 60 else "Some rain is possible" if chance >= 30 else "Rain is unlikely"
        action = "Carry an umbrella if you are going out." if chance >= 30 else "You likely will not need an umbrella."
        return f"{outlook} in {place}: the chance is {chance:g}% today. {action}"

    if _has_topic(question, temperature_words):
        if daily:
            today = daily[0]
            return f"It is {weather.temp_c:g}°C in {place} now. Today’s forecast is {today.temp_min_c:g}–{today.temp_max_c:g}°C, with {weather.condition.lower()} skies."
        return f"It is {weather.temp_c:g}°C in {place} now, with {weather.condition.lower()} skies."

    if _has_topic(question, wind_words):
        return f"Wind in {place} is {weather.wind_speed_kmh:g} km/h now. {build_role_card(role, weather, coastal).action}"

    if _has_topic(question, aqi_words):
        return f"Air quality in {place} is {weather.aqi_category.lower()}, with an AQI of {weather.aqi}. Follow local health advice if you are sensitive to air pollution."

    if _has_topic(question, humidity_words):
        return f"Humidity in {place} is {weather.humidity_pct:g}% now. The temperature is {weather.temp_c:g}°C."

    if _has_topic(question, warning_words + marine_words):
        local_indicators = []
        if weather.rain_probability_pct >= 60:
            local_indicators.append(f"rain probability is {weather.rain_probability_pct:g}%")
        if weather.wind_speed_kmh >= 35:
            local_indicators.append(f"wind speed is {weather.wind_speed_kmh:g} km/h")
        if weather.temp_c >= 38:
            local_indicators.append(f"temperature is {weather.temp_c:g}°C")
        parts = []
        if coastal.is_coastal and coastal.active_alerts:
            alert = coastal.active_alerts[0]
            parts.append(f"{alert.severity} coastal alert for {alert.point_name}: {alert.headline}. {alert.fishermen_advisory}")
        if local_indicators:
            parts.append(f"Weather alert indicators for {place}: " + "; ".join(local_indicators) + ".")
        if bulletins:
            bulletin = bulletins[0]
            parts.append(f"Latest reference bulletin: {bulletin.title}, from {bulletin.source}. {bulletin.snippet}")
        if parts:
            return " ".join(parts) + " These forecast indicators are not official emergency warnings; check local official advisories."
        return f"No local weather threshold or active coastal warning was detected for {place} in the retrieved data. Check the latest official local bulletin before making safety decisions."

    travel_words = ("travel", "train", "commute", "commuting", "drive", "road", "outside", "outdoor", "go out", "journey", "trip", "walk", "exercise", "picnic", "play", "sports")
    if _has_topic(question, travel_words):
        return f"For outdoor plans around {place}: {weather.condition.lower()} conditions, {weather.temp_c:g}°C, and a {weather.rain_probability_pct:g}% chance of rain. {build_role_card('commuter', weather, coastal).action}"

    clothing_words = ("wear", "clothes", "clothing", "jacket", "coat", "dress")
    if _has_topic(question, clothing_words):
        if weather.rain_probability_pct >= 40:
            suggestion = "Take a light raincoat or umbrella."
        elif weather.temp_c <= 18:
            suggestion = "A light jacket should be comfortable."
        elif weather.temp_c >= 32:
            suggestion = "Choose light, breathable clothing and carry water."
        else:
            suggestion = "Light everyday clothing should be comfortable."
        return f"For {place}, it is {weather.temp_c:g}°C with {weather.condition.lower()} conditions. {suggestion}"

    supported_weather_terms = (
        "weather", "forecast", "temperature", "temp", "rain", "rainfall", "wind",
        "humidity", "aqi", "air quality", "pollution", "umbrella", "farming",
        "crop", "spray", "irrigation", "harvest", "fishing", "sea", "coast",
        "alert", "warning", "storm", "cyclone", "sun", "sunny", "cloud", "cloudy",
        "fog", "visibility", "uv", "heat", "sunscreen", "मौसम", "बारिश", "हवा", "तापमान",
        "ಹವಾಮಾನ", "ಮಳೆ", "ಗಾಳಿ", "ತಾಪಮಾನ", "வானிலை", "மழை", "వాతావరణం", "వర్షం",
    )
    if not _has_topic(question, supported_weather_terms):
        return (
            "I can help with weather, forecasts, rain and wind, air quality, local alerts, "
            "travel conditions, farming advice, and coastal safety. What would you like to know?"
        )

    card = build_role_card(role, weather, coastal)
    answer = f"In {place}, it is {weather.temp_c:g}°C with {weather.condition.lower()} skies. The chance of rain is {weather.rain_probability_pct:g}%. {card.action}"
    if coastal.is_coastal and coastal.active_alerts:
        top = coastal.active_alerts[0]
        answer += f" Coastal alert: {top.severity} — {top.headline}."
    elif bulletins:
        answer += f" Latest reference: {bulletins[0].title} ({bulletins[0].source})."
    return answer


def _build_gemini_system_prompt(
    role: RoleType,
    language: str,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
    bulletins: list[RagBulletinHit],
    confidence: ConfidenceAttribution,
    marine: Optional[dict[str, Any]] = None,
) -> str:
    lang_label = LANGUAGE_NAMES.get((language or "en").split("-")[0].lower(), "English")
    forecast_lines = []
    for d in (weather.daily_10_day or [])[:10]:
        uv_part = f", UV max {d.uv_index_max:g}" if d.uv_index_max is not None else ""
        forecast_lines.append(
            f"  - {d.date}: {d.condition}, {d.temp_min_c:g} to {d.temp_max_c:g}°C, "
            f"rain chance {d.rain_probability_pct:g}%, precip {d.precipitation_mm:g} mm, "
            f"max wind {d.wind_speed_max_kmh:g} km/h{uv_part}"
        )

    marine_block = "Not applicable / inland location (no live buoy or tide-gauge reading available)."
    if marine:
        marine_block = (
            f"Open-Meteo Marine API: wave height {marine.get('wave_height_m')} m, "
            f"wave direction {marine.get('wave_direction_deg')}°, "
            f"wave period {marine.get('wave_period_s')} s, "
            f"swell height {marine.get('swell_wave_height_m')} m, "
            f"swell period {marine.get('swell_wave_period_s')} s."
        )

    coastal_lines = [
        f"Location classification: {coastal.classification} (threshold {coastal.threshold_km:g} km). "
        f"Nearest coastal point: {coastal.nearest_coastal_point.name}, {coastal.nearest_coastal_point.state_ut} "
        f"({coastal.nearest_coastal_point.distance_km:g} km {coastal.nearest_coastal_point.bearing_compass}, {coastal.nearest_coastal_point.sea_basin})."
    ]
    if coastal.active_alerts:
        for a in coastal.active_alerts[:3]:
            coastal_lines.append(
                f"  - [{a.severity}] {a.point_name}: {a.headline}. {a.description} "
                f"(Wave: {a.wave_height_m} m, Gust: {a.wind_gust_kmh} km/h). Advisory: {a.fishermen_advisory}"
            )
    else:
        coastal_lines.append("  - No active coastal alerts in the local bulletin dataset.")

    bulletin_lines = []
    for b in bulletins[:3]:
        bulletin_lines.append(f"  - [{b.bulletin_code}] {b.title} ({b.source}, {b.severity}, {b.region}): {b.snippet}")
    if not bulletin_lines:
        bulletin_lines.append("  - No matching RAG bulletins retrieved.")

    uv_str = f"{weather.uv_index:g}" if weather.uv_index is not None else "not reported"
    wind_dir_str = f"{weather.wind_direction_deg:g}°" if weather.wind_direction_deg is not None else "not reported"
    gust_str = f"{weather.wind_gusts_kmh:g} km/h" if weather.wind_gusts_kmh is not None else "not reported"
    src_names = ", ".join(s.source_name for s in weather.sources)

    return f"""You are WeatherGPT, a helpful, grounded multilingual weather assistant for India.

TARGET RESPONSE LANGUAGE: {lang_label}
USER ROLE: {role}

STRICT RULES:
1. Answer the user's exact question directly in simple, everyday language with no heavy technical jargon.
2. Write the ENTIRE response natively in {lang_label}. Zero half-English sentences or mixed-language filler when another language is selected.
3. Use ONLY the live numbers, forecasts, AQI, marine data, and RAG bulletins provided below. NEVER invent numbers, alerts, soil test results, or tide-gauge readings.
4. If the user asks about soil nutrients/testing or local crop specifics, honestly state that field soil tests must be checked directly via KVK (https://kvk.icar.gov.in) or Soil Health Card (https://soilhealth.dac.gov.in).
5. If the user asks about live tide-gauge levels, harbour signals, or offshore marine safety, honestly state when live tide-gauge/oceanic advisories must be checked directly on INCOIS (https://incois.gov.in) or IMD (https://mausam.imd.gov.in).
6. Keep responses concise (3-5 short sentences or clean bullets) and tailored to the user's role ({role}).

LIVE WEATHER & AQI DATA FOR {weather.location_name} ({weather.state_ut or 'India'}):
- Current: {weather.temp_c:g}°C (feels like {weather.feels_like_c:g}°C), {weather.condition}
- Humidity: {weather.humidity_pct:g}%, Rain chance: {weather.rain_probability_pct:g}%, Precipitation: {weather.precipitation_mm:g} mm
- Wind: {weather.wind_speed_kmh:g} km/h (direction {wind_dir_str}, gusts {gust_str})
- UV Index: {uv_str} | Sunrise: {weather.sunrise or 'not reported'} | Sunset: {weather.sunset or 'not reported'}
- Air Quality: US AQI {weather.aqi} ({weather.aqi_category}), PM2.5 {weather.pm25:g} µg/m³, PM10 {weather.pm10:g} µg/m³
- Data Mode: {weather.mode} ({weather.freshness}) | Sources: {src_names} | Confidence: {confidence.confidence_label} ({confidence.agreement_status})

10-DAY FORECAST:
{chr(10).join(forecast_lines)}

MARINE / SEA CONDITIONS:
{marine_block}

COASTAL PROXIMITY & ALERTS:
{chr(10).join(coastal_lines)}

RETRIEVED RAG BULLETINS:
{chr(10).join(bulletin_lines)}

{OFFICIAL_INDIAN_REFERENCES}
"""


def _call_gemini_sync(
    api_key: str,
    model_name: str,
    system_prompt: str,
    query: str,
    history: Optional[list[dict]] = None,
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents: list[types.Content] = []
    for turn in (history or [])[-6:]:
        t_role = "model" if turn.get("role") == "assistant" else "user"
        t_text = str(turn.get("content") or "").strip()
        if t_text:
            contents.append(types.Content(role=t_role, parts=[types.Part.from_text(text=t_text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=query)]))

    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
            max_output_tokens=600,
        ),
    )
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise RuntimeError("Gemini returned empty response text.")
    return text


async def draft_response(
    query: str,
    role: RoleType,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
    bulletins: list[RagBulletinHit],
    confidence: ConfidenceAttribution,
    language: str = "en",
    history: Optional[list[dict]] = None,
    marine: Optional[dict[str, Any]] = None,
) -> tuple[str, str]:
    """Generate a grounded answer via Google Gemini (gemini-2.5-flash) with deterministic fallback."""
    settings = get_settings()
    api_key = (settings.gemini_api_key or "").strip()
    if api_key:
        system_prompt = _build_gemini_system_prompt(
            role=role,
            language=language,
            weather=weather,
            coastal=coastal,
            bulletins=bulletins,
            confidence=confidence,
            marine=marine,
        )
        try:
            text = await asyncio.to_thread(
                _call_gemini_sync,
                api_key,
                settings.gemini_model or "gemini-2.5-flash",
                system_prompt,
                query,
                history,
            )
            return text, (settings.gemini_model or "gemini-2.5-flash")
        except Exception as exc:
            logger.warning("Gemini generation failed; using deterministic fallback: %s", exc)

    return (
        build_deterministic_grounded_answer(query, role, weather, coastal, bulletins, confidence),
        "free_grounded_responder",
    )
