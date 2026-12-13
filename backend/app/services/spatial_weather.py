"""Small-area live weather grid and rule-based farming advisory for demo use."""
from __future__ import annotations
import asyncio, math, time
from datetime import datetime, timezone
from typing import Any
import httpx
from app.services.geocoder import GeoLocation
from app.services.weather_fetcher import WMO_CODE_MAP

_GRID_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}

def _risk(temp: float, rain: float, wind: float, code: int) -> tuple[str, str]:
    if code in (95,96,99) or rain >= 80 or wind >= 55:
        return "severe", "Severe weather indicators"
    if rain >= 60 or wind >= 40 or temp >= 40:
        return "high", "High impact weather indicators"
    if rain >= 35 or wind >= 25 or temp >= 37:
        return "moderate", "Monitor changing conditions"
    return "low", "No major threshold crossed"

async def get_weather_grid(center: GeoLocation, cell_km: int = 100) -> dict[str, Any]:
    cell_km = 200 if int(cell_km) >= 150 else 100
    cache_key=f"{center.latitude:.2f}:{center.longitude:.2f}:{cell_km}"
    cached=_GRID_CACHE.get(cache_key)
    if cached and time.time()-cached[0] < 300:
        return {"cells":cached[1],"cell_km":cell_km,"data_mode":"cached","updated_at":datetime.now(timezone.utc).isoformat()}
    # Five-by-five neighbourhood grid. Cell centres are spaced by the selected cell size.
    lat_step=cell_km/111.0
    lon_step=cell_km/(111.0*max(0.25,math.cos(math.radians(center.latitude))))
    coords=[]
    for row in range(-2,3):
        for col in range(-2,3):
            lat=max(-89.0,min(89.0,center.latitude+row*lat_step))
            lon=max(-179.0,min(179.0,center.longitude+col*lon_step))
            coords.append((row,col,lat,lon))
    async with httpx.AsyncClient(timeout=12.0) as client:
        async def one(item):
            row,col,lat,lon=item
            params={"latitude":lat,"longitude":lon,"current":"temperature_2m,precipitation,weather_code,wind_speed_10m",
                    "daily":"precipitation_sum,precipitation_probability_max","hourly":"precipitation_probability","forecast_days":1,"timezone":"auto"}
            try:
                r=await client.get("https://api.open-meteo.com/v1/forecast",params=params)
                r.raise_for_status(); data=r.json(); cur=data.get("current",{}); hourly=data.get("hourly",{})
                probs=hourly.get("precipitation_probability") or []
                daily=data.get("daily",{})
                daily_prob=daily.get("precipitation_probability_max") or []
                daily_rain=daily.get("precipitation_sum") or []
                rain_prob=float(daily_prob[0] or 0) if daily_prob else (float(probs[0] or 0) if probs else 0.0)
                temp=float(cur.get("temperature_2m",0) or 0); rain=float(daily_rain[0] or 0) if daily_rain else float(cur.get("precipitation",0) or 0)
                wind=float(cur.get("wind_speed_10m",0) or 0); code=int(cur.get("weather_code",0) or 0)
                risk,reason=_risk(temp,rain_prob,wind,code)
                return {"id":f"{row}:{col}","lat":lat,"lon":lon,"row":row,"col":col,"temperature_c":round(temp,1),
                        "rainfall_mm":round(rain,1),"rain_probability_pct":round(rain_prob),"wind_kmh":round(wind,1),
                        "condition":WMO_CODE_MAP.get(code,"Weather data"),"risk":risk,"risk_reason":reason,"data_mode":"live"}
            except Exception:
                # Clearly labelled deterministic demo values keep the layer controls demonstrable offline.
                seed=abs(math.sin(lat*12.9898+lon*78.233))*10000
                temp=round(20+(seed%17),1); rain_prob=int((seed*1.73)%86); wind=round(7+(seed*0.91)%34,1)
                rainfall=round((rain_prob/100)*((seed%14)+1),1)
                risk,reason=_risk(temp,rain_prob,wind,0)
                return {"id":f"{row}:{col}","lat":lat,"lon":lon,"row":row,"col":col,"temperature_c":temp,
                        "rainfall_mm":rainfall,"rain_probability_pct":rain_prob,"wind_kmh":wind,"condition":"Illustrative demo sample",
                        "risk":risk,"risk_reason":reason,"data_mode":"demo"}
        cells=await asyncio.gather(*(one(item) for item in coords))
    mode="live" if all(c["data_mode"]=="live" for c in cells) else ("partial_live" if any(c["data_mode"]=="live" for c in cells) else "demo")
    _GRID_CACHE[cache_key]=(time.time(),cells)
    return {"cells":cells,"cell_km":cell_km,"data_mode":mode,"updated_at":datetime.now(timezone.utc).isoformat(),
            "note":"Grid values are modelled forecast samples at cell centres, not official district warnings."}

CROP_CALENDARS = {
    "rice": {"name":"Rice / Paddy", "sowing":"June–July (Kharif); November–December in suitable irrigated Rabi areas", "harvest":"October–November (Kharif); March–April (Rabi)", "duration":"about 3–5 months depending on variety", "months":[6,7,11,12], "note":"Transplanting dates depend on nursery age, water availability and the local variety."},
    "maize": {"name":"Maize", "sowing":"June–July (Kharif); October–November (Rabi) in suitable regions", "harvest":"September–October (Kharif); February–March (Rabi)", "duration":"about 3–4 months", "months":[6,7,10,11], "note":"Avoid sowing into waterlogged soil; choose a locally recommended hybrid or variety."},
    "ragi": {"name":"Ragi / Finger millet", "sowing":"June–July for the main rain-fed season in Karnataka; September–October in suitable irrigated areas", "harvest":"October–November for the main Kharif crop; January–February for later crops", "duration":"about 3–4 months", "months":[6,7,9,10], "note":"The Karnataka dates are broad regional guidance; local taluk calendars may differ."},
    "sugarcane": {"name":"Sugarcane", "sowing":"October–November (autumn) or February–March (spring), depending on the region", "harvest":"Usually 10–12 months after planting; harvest date is maturity-based", "duration":"about 10–12 months", "months":[10,11,2,3], "note":"Use healthy setts and follow the local sugar factory / agriculture department planting window."},
    "cotton": {"name":"Cotton", "sowing":"June–July with the onset of dependable monsoon rainfall", "harvest":"Picking commonly begins around October and may continue into February", "duration":"about 5–8 months, variety and region dependent", "months":[6,7], "note":"Do not sow into dry soil before dependable rainfall; follow local pest-management advisories."},
    "groundnut": {"name":"Groundnut", "sowing":"June–July (Kharif); November–December for Rabi in suitable areas", "harvest":"September–October (Kharif); March–April (Rabi)", "duration":"about 3–5 months", "months":[6,7,11,12], "note":"Harvest timing depends on pod maturity and soil moisture; avoid harvesting in wet soil."},
    "tomato": {"name":"Tomato", "sowing":"Nursery sowing is commonly planned in June–July, September–October or January–February, depending on local climate", "harvest":"Usually starts about 60–90 days after transplanting and continues in pickings", "duration":"first harvest often 2–3 months after transplanting", "months":[6,7,9,10,1,2], "note":"Tomato is highly region- and season-sensitive. Use protected nursery / disease advice during humid and rainy periods."},
    "millet": {"name":"Pearl millet / Millet", "sowing":"June–July for Kharif; September–October for suitable Rabi systems", "harvest":"September–October (Kharif); January–February (Rabi)", "duration":"about 3–4 months", "months":[6,7,9,10], "note":"This is a broad millet calendar; confirm the exact species and local variety."},
    "wheat": {"name":"Wheat", "sowing":"October–November in most North Indian plains; local dates vary by altitude and region", "harvest":"March–April in many plains areas", "duration":"about 4–5 months", "months":[10,11], "note":"This calendar is not suitable for every Indian region; use state-specific recommendations."},
    "soybean": {"name":"Soybean", "sowing":"June–July with the onset of monsoon", "harvest":"October–November", "duration":"about 3–4 months", "months":[6,7], "note":"Sow after effective rainfall when the seedbed has adequate moisture, not under standing water."},
    "potato": {"name":"Potato", "sowing":"October–November in many plains; other seasons apply in hills and southern regions", "harvest":"January–February in many plains crops", "duration":"about 3–4 months", "months":[10,11], "note":"Planting and harvest windows vary substantially by elevation and region."},
    "chickpea": {"name":"Chickpea / Gram", "sowing":"October–November after the monsoon in many regions", "harvest":"February–March", "duration":"about 4–5 months", "months":[10,11], "note":"Avoid excessive irrigation and waterlogging; follow local disease and soil-moisture advice."},
    "onion": {"name":"Onion", "sowing":"Nursery sowing commonly occurs in June–July, October–November or December–January by season and region", "harvest":"Usually about 4–5 months after transplanting", "duration":"about 4–5 months after transplanting", "months":[6,7,10,11,12,1], "note":"Onion has multiple regional seasons; choose the season recommended for the district."},
    "turmeric": {"name":"Turmeric", "sowing":"April–June, commonly before or with the onset of monsoon", "harvest":"Usually January–March, around 7–9 months after planting", "duration":"about 7–9 months", "months":[4,5,6], "note":"Requires suitable drainage and a long growing period; avoid waterlogging."},
}


def build_farming_advisory(weather, crop: str = "unspecified") -> dict[str, Any]:
    from datetime import date, timedelta

    rain=float(weather.rain_probability_pct); wind=float(weather.wind_speed_kmh); temp=float(weather.temp_c)
    precip=float(weather.precipitation_mm); daily=weather.daily_10_day or []
    crop_key=(crop or "unspecified").strip().lower().replace("/", " ")
    aliases={"paddy":"rice", "rice paddy":"rice", "finger millet":"ragi", "pearl millet":"millet", "gram":"chickpea"}
    crop_key=aliases.get(crop_key, crop_key)
    crop_info=CROP_CALENDARS.get(crop_key)
    month=date.today().month
    in_sowing_season=bool(crop_info and month in crop_info["months"])

    activities=[]
    activities.append({"activity":"Irrigation", "advice":("Rain is likely or recent rainfall is recorded. Check field moisture and drainage before irrigating." if rain >= 60 or precip >= 3 else "Check soil moisture 5–10 cm below the surface before irrigating; do not irrigate by forecast alone.")})
    activities.append({"activity":"Spraying", "advice":("Avoid spraying in rain or strong wind. Wait for a dry, calm period and follow the pesticide label." if rain >= 50 or wind >= 18 else "Weather is comparatively calmer, but check leaf wetness, wind at the field and the product label before spraying.")})
    activities.append({"activity":"Harvesting", "advice":("Rain may affect drying and storage. Keep harvested produce covered and avoid field work on waterlogged soil." if rain >= 50 else "A relatively drier period is forecast. Harvest only if the crop is mature and the field is trafficable.")})
    activities.append({"activity":"Temperature stress", "advice":("Heat stress is possible. Avoid midday field work and check crop moisture needs." if temp >= 38 else ("Cool conditions may affect sensitive crops. Follow local crop guidance." if temp <= 12 else "No extreme temperature threshold is detected in the current reading."))})

    sow_days=[]; harvest_days=[]; spray_days=[]
    for d in daily:
        try: day=date.fromisoformat(d.date)
        except Exception: continue
        rp=float(d.rain_probability_pct); mm=float(d.precipitation_mm); wk=float(getattr(d, "wind_speed_max_kmh", weather.wind_speed_kmh))
        if rp <= 45 and mm < 3 and wk < 20: sow_days.append(day.isoformat())
        if rp <= 30 and mm < 2 and wk < 25: harvest_days.append(day.isoformat())
        if rp <= 20 and mm < 1 and wk < 15: spray_days.append(day.isoformat())

    if crop_info:
        season_status=("This month is within a commonly used sowing window for this crop in some Indian regions. Confirm the district recommendation before planting." if in_sowing_season else "This month is outside the main sowing months listed in this broad India-level calendar. Check whether a local irrigated or alternate-season crop is recommended.")
        crop_plan={"name":crop_info["name"],"best_sowing_period":crop_info["sowing"],"usual_harvest_period":crop_info["harvest"],
                   "typical_duration":crop_info["duration"],"current_month_sowing_window":in_sowing_season,"season_status":season_status,
                   "regional_note":crop_info["note"]}
    else:
        crop_plan={"name":crop or "Not selected","best_sowing_period":"Select a crop to view its usual sowing season.",
                   "usual_harvest_period":"Select a crop to view its usual harvest period.","typical_duration":"—",
                   "current_month_sowing_window":False,"season_status":"Choose a crop from the list to see its crop calendar.",
                   "regional_note":"Crop calendars vary by district, variety, soil, irrigation and local agricultural guidance."}

    return {"location":weather.location_name,"crop":crop,"current":{"temperature_c":temp,"rain_probability_pct":rain,
            "rainfall_mm":precip,"wind_kmh":wind},"crop_plan":crop_plan,
            "next_10_day_windows":{"sowing_or_transplanting_days":sow_days,"dry_harvest_days":harvest_days,"calmer_spray_days":spray_days,
              "note":"These are weather-suitable days only, not a confirmation that the crop is in its correct biological stage."},
            "activities":activities,"sowing_note":"Crop suitability and sowing dates depend on district, soil type, variety and irrigation access. Use the crop calendar as general guidance and confirm with the local KVK / agriculture department.",
            "ui_labels":{"crop_calendar":"Crop calendar","best_sowing_period":"Best sowing period","usual_harvest_period":"Usual harvest period","typical_duration":"Typical crop duration","current_season":"Current season","weather_windows":"Weather-suitable days in the next 10 days","sowing_days":"Sowing / transplanting","harvest_days":"Harvesting / drying","spraying_days":"Calmer spraying window",
                         "title":"Farming weather advisory","intro":"Choose a crop to see its usual sowing and harvest seasons, plus weather-suitable workdays for the next 10 days. Calendar dates are broad regional guidance, not a district-specific official recommendation.",
                         "select_crop":"Select a crop","get_button":"Get crop calendar & advisory","loading":"Loading…",
                         "temperature":"Temperature","rain":"Rain probability","rainfall":"Rainfall now","wind":"Wind speed",
                         "no_sowing_window":"No suitable dry window identified","no_harvest_window":"No suitable dry window identified","no_spray_window":"No suitable calm window identified"},
            "source":"Weather forecast from WeatherGPT weather service plus broad India crop-season reference rules. Not an official district KVK / agriculture department calendar.",
            "updated_at":weather.fetched_at}

