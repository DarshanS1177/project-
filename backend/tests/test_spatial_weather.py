from types import SimpleNamespace

from app.services.spatial_weather import _risk, build_farming_advisory


def test_weather_risk_thresholds():
    assert _risk(28, 10, 12, 0)[0] == "low"
    assert _risk(29, 65, 20, 0)[0] == "high"
    assert _risk(30, 90, 60, 95)[0] == "severe"


def test_farming_advisory_has_activity_guidance_and_caveat():
    weather = SimpleNamespace(
        location_name="Bengaluru",
        temp_c=29.0,
        rain_probability_pct=70.0,
        precipitation_mm=4.0,
        wind_speed_kmh=22.0,
        daily_10_day=[SimpleNamespace(date="2026-12-02", rain_probability_pct=65.0, precipitation_mm=5.0)],
        fetched_at="2026-12-01T00:00:00+00:00",
    )
    result = build_farming_advisory(weather, "Ragi")
    assert result["crop"] == "Ragi"
    assert {item["activity"] for item in result["activities"]} == {
        "Irrigation", "Spraying", "Harvesting", "Temperature stress"
    }
    assert "soil type" in result["sowing_note"]
    assert result["crop_plan"]["name"] == "Ragi / Finger millet"
    assert "June" in result["crop_plan"]["best_sowing_period"]
    assert "sowing_days" in result["ui_labels"]
