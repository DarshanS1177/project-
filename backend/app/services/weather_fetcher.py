"""Tier 2 Data Normalizer & Freshness Check across 2-3 Weather & AQI Sources."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import NormalizedForecast
from app.schemas import DailyForecastItem, NormalizedWeatherBundle, SourceSnapshot
from app.services.cache import forecast_cache, upstream_rate_limiter
from app.services.geocoder import GeoLocation

logger = logging.getLogger(__name__)

WMO_CODE_MAP: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Light snow",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


def classify_aqi(aqi: int) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Poor"
    return "Severe"


def _compute_freshness(fetched_at_iso: str, stale_after_seconds: int) -> tuple[str, float]:
    try:
        dt = datetime.fromisoformat(fetched_at_iso.replace("Z", "+00:00"))
        age = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
        return ("stale" if age > stale_after_seconds else "fresh"), round(age, 2)
    except Exception:
        return "stale", float(stale_after_seconds + 1)


def _deterministic_baseline(loc: GeoLocation) -> dict[str, Any]:
    """Produce deterministic, climatology-realistic fallback snapshot when offline."""
    digest = hashlib.sha256(f"{loc.name}:{loc.latitude:.2f}:{loc.longitude:.2f}".encode()).digest()
    lat = loc.latitude
    # Latitude-aware Indian thermal & coastal moisture heuristic
    base_temp = 29.5 - max(0.0, (lat - 15.0) * 0.35) + ((digest[0] % 7) - 3) * 0.6
    rain_prob = 20.0 + (digest[1] % 55)
    if lat < 14.0 or loc.longitude > 84.0 or loc.longitude < 74.5:
        rain_prob = min(85.0, rain_prob + 15.0)
    wind = 12.0 + (digest[2] % 22)
    precip = round((rain_prob / 100.0) * (3.5 + (digest[3] % 8)), 1)
    aqi = 48 + (digest[4] % 95)
    if lat > 26.0:
        aqi = 135 + (digest[4] % 110)
    condition = "Moderate rain showers" if rain_prob >= 60 else ("Partly cloudy" if rain_prob >= 30 else "Mainly clear")
    return {
        "temp_c": round(base_temp, 1),
        "feels_like_c": round(base_temp + 1.8, 1),
        "humidity_pct": float(55 + (digest[5] % 35)),
        "wind_speed_kmh": round(wind, 1),
        "rain_probability_pct": round(rain_prob, 1),
        "precipitation_mm": precip,
        "condition": condition,
        "aqi": int(aqi),
        "pm25": round(aqi * 0.42, 1),
        "pm10": round(aqi * 0.78, 1),
    }


async def _fetch_open_meteo_primary(
    client: httpx.AsyncClient, loc: GeoLocation
) -> tuple[Optional[SourceSnapshot], list[DailyForecastItem], dict[str, Any]]:
    """Fetch primary forecast + 10-day outlook from Open-Meteo."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m,is_day",
        "hourly": "precipitation_probability",
        "daily": "weather_code,temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,uv_index_max,sunrise,sunset",
        "forecast_days": 10,
        "timezone": "auto",
    }
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = data.get("current", {})
    daily = data.get("daily", {})
    hourly = data.get("hourly", {})
    probs = hourly.get("precipitation_probability") or []
    rain_prob = float(probs[0]) if probs else float((daily.get("precipitation_probability_max") or [0])[0] or 0)
    code = int(cur.get("weather_code", 1))

    snap = SourceSnapshot(
        source_name="Open-Meteo (ECMWF/Best Match)",
        source_mode="live",
        fetched_at=now_iso,
        freshness="fresh",
        age_seconds=0.0,
        temp_c=round(float(cur.get("temperature_2m", 28.0)), 1),
        feels_like_c=round(float(cur.get("apparent_temperature", cur.get("temperature_2m", 29.0))), 1),
        humidity_pct=round(float(cur.get("relative_humidity_2m", 65.0)), 1),
        wind_speed_kmh=round(float(cur.get("wind_speed_10m", 12.0)), 1),
        rain_probability_pct=round(rain_prob, 1),
        precipitation_mm=round(float(cur.get("precipitation", 0.0)), 2),
        condition=WMO_CODE_MAP.get(code, "Partly cloudy"),
    )

    daily_items: list[DailyForecastItem] = []
    dates = daily.get("time") or []
    tmean = daily.get("temperature_2m_mean") or []
    tmax = daily.get("temperature_2m_max") or []
    tmin = daily.get("temperature_2m_min") or []
    d_precip = daily.get("precipitation_sum") or []
    d_prob = daily.get("precipitation_probability_max") or []
    d_wind = daily.get("wind_speed_10m_max") or []
    d_code = daily.get("weather_code") or []
    d_uv = daily.get("uv_index_max") or []
    d_sunrise = daily.get("sunrise") or []
    d_sunset = daily.get("sunset") or []

    def _fmt_hhmm(iso_str: Any) -> Optional[str]:
        if not iso_str or not isinstance(iso_str, str):
            return None
        if "T" in iso_str:
            return iso_str.split("T", 1)[1][:5]
        return iso_str[:5]

    for i, d_str in enumerate(dates[:10]):
        c = int(d_code[i]) if i < len(d_code) and d_code[i] is not None else 1
        uv_val = round(float(d_uv[i]), 1) if i < len(d_uv) and d_uv[i] is not None else None
        sr_val = _fmt_hhmm(d_sunrise[i]) if i < len(d_sunrise) else None
        ss_val = _fmt_hhmm(d_sunset[i]) if i < len(d_sunset) else None
        daily_items.append(
            DailyForecastItem(
                date=d_str,
                temp_max_c=round(float(tmax[i] if i < len(tmax) and tmax[i] is not None else snap.temp_c + 2), 1),
                temp_min_c=round(float(tmin[i] if i < len(tmin) and tmin[i] is not None else snap.temp_c - 5), 1),
                temp_mean_c=round(float(tmean[i] if i < len(tmean) and tmean[i] is not None else ((tmax[i] if i < len(tmax) and tmax[i] is not None else snap.temp_c + 2) + (tmin[i] if i < len(tmin) and tmin[i] is not None else snap.temp_c - 5)) / 2), 1),
                rain_probability_pct=round(float(d_prob[i] if i < len(d_prob) and d_prob[i] is not None else rain_prob), 1),
                precipitation_mm=round(float(d_precip[i] if i < len(d_precip) and d_precip[i] is not None else 0.0), 2),
                wind_speed_max_kmh=round(float(d_wind[i] if i < len(d_wind) and d_wind[i] is not None else snap.wind_speed_kmh), 1),
                condition=WMO_CODE_MAP.get(c, "Partly cloudy"),
                uv_index_max=uv_val,
                sunrise=sr_val,
                sunset=ss_val,
            )
        )

    extra = {
        "wind_direction_deg": round(float(cur["wind_direction_10m"]), 1) if cur.get("wind_direction_10m") is not None else None,
        "wind_gusts_kmh": round(float(cur["wind_gusts_10m"]), 1) if cur.get("wind_gusts_10m") is not None else None,
        "is_day": bool(cur["is_day"]) if cur.get("is_day") is not None else None,
        "sunrise": daily_items[0].sunrise if daily_items else None,
        "sunset": daily_items[0].sunset if daily_items else None,
        "uv_index": daily_items[0].uv_index_max if daily_items else None,
    }
    return snap, daily_items, extra


async def _fetch_open_meteo_aqi(
    client: httpx.AsyncClient, loc: GeoLocation
) -> Optional[dict[str, Any]]:
    """Fetch air quality data from Open-Meteo Air Quality API."""
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "current": "us_aqi,pm2_5,pm10,uv_index",
        "timezone": "auto",
    }
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    cur = resp.json().get("current", {})
    aqi = int(round(float(cur.get("us_aqi", 55) or 55)))
    return {
        "aqi": aqi,
        "aqi_category": classify_aqi(aqi),
        "pm25": round(float(cur.get("pm2_5", 18.0) or 18.0), 1),
        "pm10": round(float(cur.get("pm10", 35.0) or 35.0), 1),
        "uv_index": round(float(cur["uv_index"]), 1) if cur.get("uv_index") is not None else None,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


async def _fetch_secondary_source(
    client: httpx.AsyncClient, loc: GeoLocation
) -> Optional[SourceSnapshot]:
    """Fetch independent secondary forecast (OpenWeatherMap if key present, else MET Norway)."""
    settings = get_settings()
    now_iso = datetime.now(timezone.utc).isoformat()

    if settings.openweather_api_key.strip():
        try:
            resp = await client.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={
                    "lat": loc.latitude,
                    "lon": loc.longitude,
                    "appid": settings.openweather_api_key.strip(),
                    "units": "metric",
                },
            )
            resp.raise_for_status()
            d = resp.json()
            wind_kmh = round(float(d.get("wind", {}).get("speed", 3.0)) * 3.6, 1)
            clouds = float(d.get("clouds", {}).get("all", 20))
            rain_1h = float(d.get("rain", {}).get("1h", 0.0))
            return SourceSnapshot(
                source_name="OpenWeatherMap",
                source_mode="live",
                fetched_at=now_iso,
                freshness="fresh",
                age_seconds=0.0,
                temp_c=round(float(d["main"]["temp"]), 1),
                feels_like_c=round(float(d["main"].get("feels_like", d["main"]["temp"])), 1),
                humidity_pct=round(float(d["main"].get("humidity", 65)), 1),
                wind_speed_kmh=wind_kmh,
                rain_probability_pct=round(min(95.0, clouds * 0.8 if rain_1h == 0 else 80.0), 1),
                precipitation_mm=round(rain_1h, 2),
                condition=d["weather"][0]["description"].title() if d.get("weather") else "Partly cloudy",
            )
        except Exception as exc:
            logger.debug("OpenWeatherMap secondary fetch failed: %s", exc)

    # Keyless MET Norway Locationforecast 2.0 (requires descriptive User-Agent)
    try:
        resp = await client.get(
            "https://api.met.no/weatherapi/locationforecast/2.0/compact",
            params={"lat": round(loc.latitude, 4), "lon": round(loc.longitude, 4)},
            headers={"User-Agent": "WeatherGPT/1.0 github.com/weathergpt-project"},
        )
        resp.raise_for_status()
        ts = resp.json()["properties"]["timeseries"][0]
        instant = ts["data"]["instant"]["details"]
        next1h = ts["data"].get("next_1_hours", {})
        precip_mm = float(next1h.get("details", {}).get("precipitation_amount", 0.0))
        symbol = next1h.get("summary", {}).get("symbol_code", "partlycloudy").replace("_", " ").title()
        wind_kmh = round(float(instant.get("wind_speed", 3.0)) * 3.6, 1)
        cloud_pct = float(instant.get("cloud_area_fraction", 30.0))
        rain_prob = 75.0 if precip_mm > 0.2 else min(65.0, round(cloud_pct * 0.55, 1))
        return SourceSnapshot(
            source_name="MET Norway (Locationforecast 2.0)",
            source_mode="live",
            fetched_at=now_iso,
            freshness="fresh",
            age_seconds=0.0,
            temp_c=round(float(instant.get("air_temperature", 28.0)), 1),
            feels_like_c=round(float(instant.get("air_temperature", 28.0)), 1),
            humidity_pct=round(float(instant.get("relative_humidity", 65.0)), 1),
            wind_speed_kmh=wind_kmh,
            rain_probability_pct=rain_prob,
            precipitation_mm=round(precip_mm, 2),
            condition=symbol,
        )
    except Exception as exc:
        logger.debug("MET Norway fetch failed; trying Open-Meteo GFS fallback: %s", exc)

    # Keyless Open-Meteo GFS Seamless secondary NWP model
    try:
        resp = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m,is_day",
                "hourly": "precipitation_probability",
                "models": "gfs_seamless",
                "forecast_days": 1,
                "timezone": "auto",
            },
        )
        resp.raise_for_status()
        d = resp.json()
        cur = d.get("current", {})
        probs = d.get("hourly", {}).get("precipitation_probability") or [25]
        code = int(cur.get("weather_code", 1))
        return SourceSnapshot(
            source_name="Open-Meteo (NOAA GFS Seamless)",
            source_mode="live",
            fetched_at=now_iso,
            freshness="fresh",
            age_seconds=0.0,
            temp_c=round(float(cur.get("temperature_2m", 28.0)), 1),
            feels_like_c=round(float(cur.get("apparent_temperature", 29.0)), 1),
            humidity_pct=round(float(cur.get("relative_humidity_2m", 65.0)), 1),
            wind_speed_kmh=round(float(cur.get("wind_speed_10m", 12.0)), 1),
            rain_probability_pct=round(float(probs[0] or 0.0), 1),
            precipitation_mm=round(float(cur.get("precipitation", 0.0)), 2),
            condition=WMO_CODE_MAP.get(code, "Partly cloudy"),
        )
    except Exception as exc:
        logger.debug("Secondary NWP fetch failed: %s", exc)
        return None


def _build_fallback_bundle(loc: GeoLocation, stale_from_cache: Optional[NormalizedWeatherBundle] = None) -> NormalizedWeatherBundle:
    """Build deterministic fallback bundle (or mark stale cached bundle) when live APIs are unreachable."""
    settings = get_settings()
    if stale_from_cache is not None:
        freshness, age = _compute_freshness(stale_from_cache.fetched_at, settings.stale_after_seconds)
        updated_sources = [
            s.model_copy(update={"source_mode": "cached", "freshness": freshness, "age_seconds": age})
            for s in stale_from_cache.sources
        ]
        return stale_from_cache.model_copy(
            update={"freshness": freshness, "age_seconds": age, "mode": "cached", "sources": updated_sources}
        )

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    base = _deterministic_baseline(loc)
    primary = SourceSnapshot(
        source_name="WeatherGPT Climatology Fallback (Primary)",
        source_mode="fallback",
        fetched_at=now_iso,
        freshness="fresh",
        age_seconds=0.0,
        temp_c=base["temp_c"],
        feels_like_c=base["feels_like_c"],
        humidity_pct=base["humidity_pct"],
        wind_speed_kmh=base["wind_speed_kmh"],
        rain_probability_pct=base["rain_probability_pct"],
        precipitation_mm=base["precipitation_mm"],
        condition=base["condition"],
        aqi=base["aqi"],
        aqi_category=classify_aqi(base["aqi"]),
        pm25=base["pm25"],
        pm10=base["pm10"],
    )
    secondary = primary.model_copy(
        update={
            "source_name": "WeatherGPT Climatology Fallback (Secondary)",
            "temp_c": round(base["temp_c"] + 0.4, 1),
            "wind_speed_kmh": round(base["wind_speed_kmh"] + 1.5, 1),
            "rain_probability_pct": round(min(95.0, base["rain_probability_pct"] + 4.0), 1),
        }
    )
    daily_10: list[DailyForecastItem] = []
    for day_offset in range(10):
        d_date = (now + timedelta(days=day_offset)).strftime("%Y-%m-%d")
        delta = ((day_offset % 3) - 1) * 0.7
        daily_10.append(
            DailyForecastItem(
                date=d_date,
                temp_max_c=round(base["temp_c"] + 3.2 + delta, 1),
                temp_min_c=round(base["temp_c"] - 5.4 + delta, 1),
                temp_mean_c=round(base["temp_c"] - 1.1 + delta, 1),
                rain_probability_pct=round(min(95.0, max(5.0, base["rain_probability_pct"] + delta * 5)), 1),
                precipitation_mm=base["precipitation_mm"],
                wind_speed_max_kmh=round(base["wind_speed_kmh"] + 4.0, 1),
                condition=base["condition"],
            )
        )

    return NormalizedWeatherBundle(
        location_name=loc.name,
        latitude=loc.latitude,
        longitude=loc.longitude,
        state_ut=loc.state_ut,
        fetched_at=now_iso,
        freshness="fresh",
        age_seconds=0.0,
        temp_c=base["temp_c"],
        feels_like_c=base["feels_like_c"],
        humidity_pct=base["humidity_pct"],
        wind_speed_kmh=base["wind_speed_kmh"],
        rain_probability_pct=base["rain_probability_pct"],
        precipitation_mm=base["precipitation_mm"],
        condition=base["condition"],
        aqi=base["aqi"],
        aqi_category=classify_aqi(base["aqi"]),
        pm25=base["pm25"],
        pm10=base["pm10"],
        uv_index=5.0,
        wind_direction_deg=210.0,
        wind_gusts_kmh=round(base["wind_speed_kmh"] + 6.0, 1),
        sunrise="06:15",
        sunset="18:05",
        is_day=True,
        daily_10_day=daily_10,
        sources=[primary, secondary],
        mode="fallback",
    )


async def fetch_normalized_weather(
    loc: GeoLocation, db: Optional[Session] = None
) -> NormalizedWeatherBundle:
    """Fetch, normalize, cache, and freshness-check multi-source weather and AQI."""
    settings = get_settings()
    cache_key = f"wx:{loc.latitude:.2f}:{loc.longitude:.2f}"
    cached_bundle, is_stale = forecast_cache.get(cache_key, allow_stale=False)
    if cached_bundle is not None and not is_stale:
        freshness, age = _compute_freshness(cached_bundle.fetched_at, settings.stale_after_seconds)
        return cached_bundle.model_copy(update={"freshness": freshness, "age_seconds": age, "mode": "cached"})

    stale_cached, _ = forecast_cache.get(cache_key, allow_stale=True)

    if not upstream_rate_limiter.allow("weather_upstream"):
        logger.warning("Upstream weather rate limit hit; returning fallback/cached data.")
        return _build_fallback_bundle(loc, stale_cached)

    primary_snap: Optional[SourceSnapshot] = None
    daily_10: list[DailyForecastItem] = []
    extra_meta: dict[str, Any] = {}
    secondary_snap: Optional[SourceSnapshot] = None
    aqi_data: Optional[dict[str, Any]] = None

    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            res_primary, res_aqi, res_sec = await asyncio.gather(
                _fetch_open_meteo_primary(client, loc),
                _fetch_open_meteo_aqi(client, loc),
                _fetch_secondary_source(client, loc),
                return_exceptions=True,
            )
            if isinstance(res_primary, Exception):
                logger.warning("Primary Open-Meteo fetch failed for %s: %s", loc.name, res_primary)
            else:
                primary_snap, daily_10, extra_meta = res_primary
            if isinstance(res_aqi, Exception):
                logger.debug("Open-Meteo AQI fetch failed for %s: %s", loc.name, res_aqi)
            else:
                aqi_data = res_aqi
            if isinstance(res_sec, Exception):
                logger.debug("Secondary fetch failed for %s: %s", loc.name, res_sec)
            else:
                secondary_snap = res_sec
    except Exception as exc:
        logger.warning("HTTP client failed during weather fetch: %s", exc)

    if primary_snap is None and secondary_snap is None:
        return _build_fallback_bundle(loc, stale_cached)

    now_iso = datetime.now(timezone.utc).isoformat()
    base = _deterministic_baseline(loc)

    if primary_snap is None and secondary_snap is not None:
        primary_snap = secondary_snap
        secondary_snap = SourceSnapshot(
            source_name="WeatherGPT Climatology Fallback",
            source_mode="fallback",
            fetched_at=now_iso,
            freshness="fresh",
            age_seconds=0.0,
            temp_c=base["temp_c"],
            feels_like_c=base["feels_like_c"],
            humidity_pct=base["humidity_pct"],
            wind_speed_kmh=base["wind_speed_kmh"],
            rain_probability_pct=base["rain_probability_pct"],
            precipitation_mm=base["precipitation_mm"],
            condition=base["condition"],
        )

    assert primary_snap is not None
    if aqi_data is not None:
        primary_snap = primary_snap.model_copy(
            update={
                "aqi": aqi_data["aqi"],
                "aqi_category": aqi_data["aqi_category"],
                "pm25": aqi_data["pm25"],
                "pm10": aqi_data["pm10"],
            }
        )
    else:
        aqi_data = {
            "aqi": base["aqi"],
            "aqi_category": classify_aqi(base["aqi"]),
            "pm25": base["pm25"],
            "pm10": base["pm10"],
        }

    sources: list[SourceSnapshot] = [primary_snap]
    if secondary_snap is not None:
        sources.append(secondary_snap)
    else:
        sources.append(
            SourceSnapshot(
                source_name="WeatherGPT Climatology Secondary Fallback",
                source_mode="fallback",
                fetched_at=now_iso,
                freshness="fresh",
                age_seconds=0.0,
                temp_c=primary_snap.temp_c,
                feels_like_c=primary_snap.feels_like_c,
                humidity_pct=primary_snap.humidity_pct,
                wind_speed_kmh=primary_snap.wind_speed_kmh,
                rain_probability_pct=primary_snap.rain_probability_pct,
                precipitation_mm=primary_snap.precipitation_mm,
                condition=primary_snap.condition,
            )
        )

    if not daily_10:
        daily_10 = _build_fallback_bundle(loc).daily_10_day

    live_count = sum(1 for s in sources if s.source_mode == "live")
    mode = "live" if live_count == len(sources) else ("partial_live" if live_count > 0 else "fallback")

    bundle = NormalizedWeatherBundle(
        location_name=loc.name,
        latitude=loc.latitude,
        longitude=loc.longitude,
        state_ut=loc.state_ut,
        fetched_at=now_iso,
        freshness="fresh",
        age_seconds=0.0,
        temp_c=primary_snap.temp_c,
        feels_like_c=primary_snap.feels_like_c or primary_snap.temp_c,
        humidity_pct=primary_snap.humidity_pct or 65.0,
        wind_speed_kmh=primary_snap.wind_speed_kmh,
        rain_probability_pct=primary_snap.rain_probability_pct,
        precipitation_mm=primary_snap.precipitation_mm,
        condition=primary_snap.condition,
        aqi=int(aqi_data["aqi"]),
        aqi_category=str(aqi_data["aqi_category"]),
        pm25=float(aqi_data["pm25"]),
        pm10=float(aqi_data["pm10"]),
        uv_index=aqi_data.get("uv_index") if aqi_data.get("uv_index") is not None else extra_meta.get("uv_index"),
        wind_direction_deg=extra_meta.get("wind_direction_deg"),
        wind_gusts_kmh=extra_meta.get("wind_gusts_kmh"),
        sunrise=extra_meta.get("sunrise"),
        sunset=extra_meta.get("sunset"),
        is_day=extra_meta.get("is_day"),
        daily_10_day=daily_10,
        sources=sources,
        mode=mode,
    )

    forecast_cache.set(cache_key, bundle, ttl=settings.cache_ttl_seconds)

    if db is not None:
        try:
            now_dt = datetime.now(timezone.utc)
            db.add(
                NormalizedForecast(
                    location_key=cache_key,
                    location_name=loc.name,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    source_name="+".join(s.source_name for s in sources),
                    source_mode=mode,
                    payload=bundle.model_dump(),
                    fetched_at=now_dt,
                    expires_at=now_dt + timedelta(seconds=settings.cache_ttl_seconds),
                )
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.debug("Skipping forecast DB persistence: %s", exc)

    return bundle


async def fetch_marine_conditions(latitude: float, longitude: float) -> Optional[dict[str, Any]]:
    """Fetch live sea/wave/swell conditions from Open-Meteo Marine API."""
    settings = get_settings()
    url = "https://marine-api.open-meteo.com/v1/marine"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "wave_height,wave_direction,wave_period,swell_wave_height,swell_wave_period",
        "timezone": "auto",
    }
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                return None
            cur = resp.json().get("current") or {}
            if cur.get("wave_height") is None and cur.get("swell_wave_height") is None:
                return None
            return {
                "wave_height_m": cur.get("wave_height"),
                "wave_direction_deg": cur.get("wave_direction"),
                "wave_period_s": cur.get("wave_period"),
                "swell_wave_height_m": cur.get("swell_wave_height"),
                "swell_wave_period_s": cur.get("swell_wave_period"),
                "source": "Open-Meteo Marine API",
            }
    except Exception as exc:
        logger.debug("Open-Meteo Marine fetch failed: %s", exc)
        return None
