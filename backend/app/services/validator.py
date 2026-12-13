"""Tier 3 Rule-Based Fact Validator: checks numerical & alert claims against retrieved data."""

from __future__ import annotations

from typing import Any, Optional

import re

from app.schemas import (
    CoastalAlertResponse,
    ConfidenceAttribution,
    FactValidationResult,
    NormalizedWeatherBundle,
    RagBulletinHit,
)

# Match numbers followed by weather/distance/alert units or preceded by AQI/Confidence
METRIC_PATTERNS: list[tuple[str, re.Pattern[str], float]] = [
    ("temperature", re.compile(r"(-?\d+(?:\.\d+)?)\s*°?\s*[Cc]\b"), 1.0),
    ("percentage", re.compile(r"(\d+(?:\.\d+)?)\s*%"), 2.0),
    ("wind_speed", re.compile(r"(\d+(?:\.\d+)?)\s*(?:km/h|kmph)\b", re.IGNORECASE), 2.0),
    ("precipitation", re.compile(r"(\d+(?:\.\d+)?)\s*mm\b", re.IGNORECASE), 0.5),
    ("distance", re.compile(r"(\d+(?:\.\d+)?)\s*km\b(?!/)", re.IGNORECASE), 1.5),
    ("wave_height", re.compile(r"(\d+(?:\.\d+)?)\s*m\b", re.IGNORECASE), 0.3),
    ("aqi", re.compile(r"\bAQI\s*(?:of|is|:)?\s*(\d+(?:\.\d+)?)", re.IGNORECASE), 3.0),
]


def _collect_allowed_numbers(
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
    bulletins: list[RagBulletinHit],
    confidence: ConfidenceAttribution,
    marine: Optional[dict[str, Any]] = None,
) -> dict[str, list[float]]:
    allowed: dict[str, list[float]] = {
        "temperature": [weather.temp_c, weather.feels_like_c],
        "percentage": [weather.humidity_pct, weather.rain_probability_pct],
        "wind_speed": [weather.wind_speed_kmh] + ([weather.wind_gusts_kmh] if weather.wind_gusts_kmh is not None else []),
        "precipitation": [weather.precipitation_mm],
        "distance": [coastal.nearest_coastal_point.distance_km, coastal.threshold_km]
        + [p.distance_km for p in coastal.nearby_coastal_points],
        "wave_height": [float(v) for k in ("wave_height_m", "swell_wave_height_m") if marine and (v := marine.get(k)) is not None],
        "aqi": [float(weather.aqi), weather.pm25, weather.pm10],
    }

    for src in weather.sources:
        allowed["temperature"].append(src.temp_c)
        if src.feels_like_c is not None:
            allowed["temperature"].append(src.feels_like_c)
        if src.humidity_pct is not None:
            allowed["percentage"].append(src.humidity_pct)
        allowed["percentage"].append(src.rain_probability_pct)
        allowed["wind_speed"].append(src.wind_speed_kmh)
        allowed["precipitation"].append(src.precipitation_mm)
        if src.aqi is not None:
            allowed["aqi"].append(float(src.aqi))

    for day in weather.daily_10_day:
        allowed["temperature"].extend([day.temp_max_c, day.temp_min_c])
        allowed["percentage"].append(day.rain_probability_pct)
        allowed["precipitation"].append(day.precipitation_mm)
        allowed["wind_speed"].append(day.wind_speed_max_kmh)

    for alert in coastal.active_alerts:
        if alert.wave_height_m is not None:
            allowed["wave_height"].append(alert.wave_height_m)
        if alert.wind_gust_kmh is not None:
            allowed["wind_speed"].append(alert.wind_gust_kmh)

    # Extract any numbers inside retrieved RAG bulletins / alert text so referenced numbers are allowed
    corpus = " ".join(
        [b.snippet for b in bulletins] + [a.description + " " + a.headline for a in coastal.active_alerts]
    )
    for key, pattern, _ in METRIC_PATTERNS:
        for m in pattern.finditer(corpus):
            try:
                allowed[key].append(float(m.group(1)))
            except ValueError:
                pass

    # Standard threshold numbers mentioned in domain advice (e.g. 15 km/h spraying rule, 50% rain)
    allowed["percentage"].extend([50.0, 65.0])
    allowed["wind_speed"].extend([15.0, 35.0])
    allowed["aqi"].extend([150.0, 151.0])

    return allowed


def validate_and_ground_response(
    drafted_text: str,
    fallback_grounded_text: str,
    weather: NormalizedWeatherBundle,
    coastal: CoastalAlertResponse,
    bulletins: list[RagBulletinHit],
    confidence: ConfidenceAttribution,
    marine: Optional[dict[str, Any]] = None,
) -> tuple[str, FactValidationResult]:
    """Verify numerical claims in drafted text; fall back to verified text if unsupported numbers exist."""
    allowed = _collect_allowed_numbers(weather, coastal, bulletins, confidence, marine=marine)
    unsupported: list[str] = []
    checked = 0

    for metric_type, pattern, tol in METRIC_PATTERNS:
        candidates = allowed.get(metric_type, [])
        for m in pattern.finditer(drafted_text):
            checked += 1
            try:
                val = float(m.group(1))
            except ValueError:
                continue
            if not any(abs(val - ref) <= tol for ref in candidates):
                unsupported.append(f"{metric_type}: {m.group(0)}")

    if unsupported:
        return fallback_grounded_text, FactValidationResult(
            passed=True,
            hallucination_detected=True,
            checked_claims_count=checked,
            unsupported_claims=unsupported,
            corrected=True,
        )

    return drafted_text, FactValidationResult(
        passed=True,
        hallucination_detected=False,
        checked_claims_count=checked,
        unsupported_claims=[],
        corrected=False,
    )
