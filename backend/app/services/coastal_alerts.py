"""Coastal alerts & Haversine proximity engine across all 13 coastal states/UTs of India."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import CoastalAlert, CoastalPoint
from app.schemas import (
    CoastalAlertItem,
    CoastalAlertResponse,
    NearestCoastalPointInfo,
    RoleType,
)
from app.services.geocoder import GeoLocation

EARTH_RADIUS_KM = 6371.0088
COMPASS_16 = [
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute exact great-circle Haversine distance in kilometers."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def compass_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, str]:
    """Compute initial forward azimuth bearing in degrees and 16-point compass string."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    x = math.sin(dlambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    deg = (math.degrees(math.atan2(x, y)) + 360.0) % 360.0
    idx = int((deg + 11.25) // 22.5) % 16
    return round(deg, 1), COMPASS_16[idx]


def _build_coastal_role_guidance(
    is_coastal: bool,
    nearest: NearestCoastalPointInfo,
    alerts: list[CoastalAlertItem],
    role: RoleType,
) -> str:
    top_alert = alerts[0] if alerts else None
    if not is_coastal:
        if top_alert and top_alert.severity in ("Orange", "Red"):
            return (
                f"Location is inland ({nearest.distance_km} km {nearest.bearing_compass} of "
                f"{nearest.name}, {nearest.state_ut}). No direct marine surge here, though "
                f"{top_alert.severity} coastal weather ({top_alert.headline}) may bring outer rain bands."
            )
        return (
            f"Location is inland ({nearest.distance_km} km from nearest coast at "
            f"{nearest.name}, {nearest.state_ut} along {nearest.sea_basin}); marine/high-wave hazards do not directly apply."
        )

    if role in ("fisherman", "coast_guard"):
        if top_alert:
            return f"[{top_alert.severity}] {top_alert.fishermen_advisory}"
        return f"Coastal zone near {nearest.name} ({nearest.sea_basin}). Verify harbour signals before sea departure."
    if role == "farmer":
        if top_alert and top_alert.severity in ("Orange", "Red"):
            return f"Coastal farm caution near {nearest.name}: clear field drainage and secure standing crops ahead of {top_alert.headline.lower()}."
        return f"Coastal agricultural zone near {nearest.name}; monitor salt-spray wind gusts before foliar spraying."
    if role == "commuter":
        if top_alert and top_alert.severity in ("Orange", "Red"):
            return f"Avoid sea-facing roads and low-lying coastal causeways near {nearest.name} due to {top_alert.severity} alert."
        return f"Normal coastal commute near {nearest.name}; watch for gusty sea breeze on coastal bridges."
    if role == "student":
        if top_alert and top_alert.severity in ("Orange", "Red"):
            return f"Avoid beaches and waterfronts near {nearest.name} while {top_alert.severity} marine advisory is active."
        return f"Follow local lifeguard flags if visiting beaches near {nearest.name}."

    if top_alert:
        return f"Active {top_alert.severity} coastal advisory near {nearest.name} ({nearest.state_ut}): {top_alert.headline}."
    return f"Coastal zone near {nearest.name} ({nearest.state_ut}); no severe marine warnings currently active."


def get_coastal_alerts_for_location(
    db: Session,
    loc: GeoLocation,
    role: RoleType = "general",
    threshold_km: Optional[float] = None,
    state_filter: Optional[str] = None,
) -> CoastalAlertResponse:
    """Compute nearest Indian coastal point(s) and return active alerts for the nearest coastal region."""
    settings = get_settings()
    eff_threshold = threshold_km if threshold_km is not None else settings.coastal_threshold_km

    stmt = select(CoastalPoint)
    if state_filter:
        stmt = stmt.where(CoastalPoint.state_ut.ilike(f"%{state_filter.strip()}%"))
    points = db.execute(stmt).scalars().all()
    if not points and state_filter:
        points = db.execute(select(CoastalPoint)).scalars().all()

    scored: list[tuple[float, CoastalPoint]] = []
    for cp in points:
        dist = haversine_km(loc.latitude, loc.longitude, cp.latitude, cp.longitude)
        scored.append((dist, cp))
    scored.sort(key=lambda item: item[0])

    nearby_info: list[NearestCoastalPointInfo] = []
    for dist, cp in scored[:5]:
        deg, comp = compass_bearing(loc.latitude, loc.longitude, cp.latitude, cp.longitude)
        nearby_info.append(
            NearestCoastalPointInfo(
                point_code=cp.point_code,
                name=cp.name,
                state_ut=cp.state_ut,
                territory_type=cp.territory_type,
                sea_basin=cp.sea_basin,
                latitude=cp.latitude,
                longitude=cp.longitude,
                distance_km=dist,
                bearing_deg=deg,
                bearing_compass=comp,
                zone_description=cp.zone_description,
            )
        )

    nearest = nearby_info[0]
    is_coastal = nearest.distance_km <= eff_threshold

    # Fetch active alerts for the nearest coastal point, plus state_ut / top-3 nearest points
    nearby_point_ids = [cp.id for _, cp in scored[:3]]
    alerts_rows = db.execute(
        select(CoastalAlert, CoastalPoint)
        .join(CoastalPoint, CoastalAlert.coastal_point_id == CoastalPoint.id)
        .where(
            CoastalAlert.is_active.is_(True),
            (CoastalAlert.coastal_point_id.in_(nearby_point_ids))
            | (CoastalAlert.state_ut == nearest.state_ut),
        )
    ).all()

    # Order alerts so exact nearest point or highest severity comes first
    severity_rank = {"Red": 0, "Orange": 1, "Yellow": 2, "Green": 3}
    alerts_rows.sort(
        key=lambda row: (
            0 if row[1].point_code == nearest.point_code else 1,
            severity_rank.get(row[0].severity, 4),
        )
    )

    active_alerts: list[CoastalAlertItem] = []
    sources_set: list[str] = []
    for ca, cp in alerts_rows:
        active_alerts.append(
            CoastalAlertItem(
                alert_code=ca.alert_code,
                point_name=cp.name,
                state_ut=ca.state_ut,
                sea_basin=ca.sea_basin,
                alert_type=ca.alert_type,
                severity=ca.severity,
                headline=ca.headline,
                description=ca.description,
                wave_height_m=ca.wave_height_m,
                wind_gust_kmh=ca.wind_gust_kmh,
                fishermen_advisory=ca.fishermen_advisory,
                source=ca.source,
                source_mode=ca.source_mode,
                issued_at=ca.issued_at.isoformat(),
                valid_until=ca.valid_until.isoformat(),
            )
        )
        if ca.source not in sources_set:
            sources_set.append(ca.source)

    if not sources_set:
        sources_set.append("IMD / INCOIS Coastal Reference Registry")

    guidance = _build_coastal_role_guidance(is_coastal, nearest, active_alerts, role)

    return CoastalAlertResponse(
        query_location=loc.name,
        latitude=loc.latitude,
        longitude=loc.longitude,
        is_coastal=is_coastal,
        classification="coastal" if is_coastal else "inland",
        threshold_km=eff_threshold,
        nearest_coastal_point=nearest,
        nearby_coastal_points=nearby_info,
        active_alerts=active_alerts,
        role_guidance=guidance,
        sources=sources_set,
        timestamp=datetime.now(timezone.utc).isoformat(),
        disclaimer=(
            "Coastal proximity and alerts are synthesized from WeatherGPT's IMD/INCOIS reference dataset. "
            "Not an official warning authority; verify marine departures with IMD and INCOIS."
        ),
    )
