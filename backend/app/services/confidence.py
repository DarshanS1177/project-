"""Tier 3 Confidence & Source Attributor."""

from __future__ import annotations

from app.schemas import ConfidenceAttribution, ConfidenceLabel, NormalizedWeatherBundle

OFFICIAL_DISCLAIMER = (
    "WeatherGPT is an AI advisory tool summarizing open weather feeds and reference bulletins. "
    "It is NOT an official meteorological or disaster-management authority—always consult IMD, INCOIS, or NDMA for life-safety decisions."
)


def compute_confidence(weather: NormalizedWeatherBundle) -> ConfidenceAttribution:
    """Compare multi-source weather snapshots and attribute confidence & sources."""
    sources = weather.sources
    if len(sources) < 2:
        score = 0.52 if weather.mode == "live" else 0.40
        label: ConfidenceLabel = "Medium" if score >= 0.5 else "Low"
        return ConfidenceAttribution(
            confidence_label=label,
            confidence_score=round(score, 2),
            agreement_status="single_source",
            temp_spread_c=0.0,
            rain_prob_spread_pct=0.0,
            wind_spread_kmh=0.0,
            sources=[
                {
                    "name": s.source_name,
                    "mode": s.source_mode,
                    "fetched_at": s.fetched_at,
                    "freshness": s.freshness,
                }
                for s in sources
            ],
            disclaimer=OFFICIAL_DISCLAIMER,
        )

    temps = [s.temp_c for s in sources]
    rains = [s.rain_probability_pct for s in sources]
    winds = [s.wind_speed_kmh for s in sources]

    temp_spread = round(max(temps) - min(temps), 2)
    rain_spread = round(max(rains) - min(rains), 2)
    wind_spread = round(max(winds) - min(winds), 2)

    score = 0.92
    if temp_spread > 4.0:
        score -= 0.22
    elif temp_spread > 2.0:
        score -= 0.10

    if rain_spread > 35.0:
        score -= 0.25
    elif rain_spread > 15.0:
        score -= 0.10

    if wind_spread > 15.0:
        score -= 0.15
    elif wind_spread > 8.0:
        score -= 0.06

    live_count = sum(1 for s in sources if s.source_mode == "live")
    if live_count == 0:
        score -= 0.22
        agreement_status = "fallback_mode"
    elif live_count == 1:
        score -= 0.10
        agreement_status = "partial_live_agreement" if temp_spread <= 2.5 and rain_spread <= 25.0 else "partial_disagreement"
    else:
        if temp_spread <= 2.5 and rain_spread <= 20.0 and wind_spread <= 10.0:
            agreement_status = "agree"
        elif temp_spread <= 4.5 and rain_spread <= 35.0:
            agreement_status = "partial_agreement"
        else:
            agreement_status = "disagree"

    if weather.freshness == "stale":
        score -= 0.12

    score = max(0.2, min(0.98, round(score, 2)))
    if score >= 0.78:
        label = "High"
    elif score >= 0.55:
        label = "Medium"
    else:
        label = "Low"

    return ConfidenceAttribution(
        confidence_label=label,
        confidence_score=score,
        agreement_status=agreement_status,
        temp_spread_c=temp_spread,
        rain_prob_spread_pct=rain_spread,
        wind_spread_kmh=wind_spread,
        sources=[
            {
                "name": s.source_name,
                "mode": s.source_mode,
                "fetched_at": s.fetched_at,
                "freshness": s.freshness,
            }
            for s in sources
        ],
        disclaimer=OFFICIAL_DISCLAIMER,
    )
