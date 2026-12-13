"""Tests for complete Indian coastal coverage, Haversine proximity, and coastal alerts."""

from __future__ import annotations

from sqlalchemy import select

from app.db.models import CoastalPoint
from app.services.coastal_alerts import compass_bearing, get_coastal_alerts_for_location, haversine_km
from app.services.geocoder import GeoLocation


EXPECTED_COASTAL_STATES_AND_UTS = {
    "Gujarat",
    "Maharashtra",
    "Goa",
    "Karnataka",
    "Kerala",
    "Tamil Nadu",
    "Andhra Pradesh",
    "Odisha",
    "West Bengal",
    "Puducherry",
    "Andaman and Nicobar Islands",
    "Lakshadweep",
    "Dadra and Nagar Haveli and Daman and Diu",
}


def test_all_13_indian_coastal_states_and_uts_seeded(db_session):
    points = db_session.execute(select(CoastalPoint)).scalars().all()
    states_uts = {p.state_ut for p in points}
    assert EXPECTED_COASTAL_STATES_AND_UTS.issubset(states_uts)
    assert len(points) >= 60

    basins = {p.sea_basin for p in points}
    assert "Arabian Sea" in basins
    assert "Bay of Bengal" in basins
    assert "Andaman Sea" in basins
    assert "Lakshadweep Sea" in basins


def test_haversine_and_bearing_math():
    # Bengaluru to Chennai is roughly ~290 km East
    dist = haversine_km(12.9716, 77.5946, 13.0827, 80.2897)
    assert 275.0 <= dist <= 310.0
    deg, comp = compass_bearing(12.9716, 77.5946, 13.0827, 80.2897)
    assert 80.0 <= deg <= 100.0
    assert comp == "E"


def test_inland_vs_coastal_classification(db_session):
    bengaluru = GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka")
    blr_resp = get_coastal_alerts_for_location(db_session, bengaluru, role="general")
    assert blr_resp.is_coastal is False
    assert blr_resp.classification == "inland"
    assert blr_resp.nearest_coastal_point.distance_km > 200.0

    kochi = GeoLocation("Kochi", 9.9312, 76.2673, "Kerala")
    kochi_resp = get_coastal_alerts_for_location(db_session, kochi, role="fisherman")
    assert kochi_resp.is_coastal is True
    assert kochi_resp.classification == "coastal"
    assert kochi_resp.nearest_coastal_point.state_ut == "Kerala"
    assert len(kochi_resp.active_alerts) >= 1
    assert "Fishermen" in kochi_resp.role_guidance or "NOT to venture" in kochi_resp.role_guidance
