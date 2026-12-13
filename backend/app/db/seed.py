"""Idempotent database seeder for Indian coastal points, coastal alerts, and RAG bulletins."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CoastalAlert, CoastalPoint, OfficialBulletin
from app.db.session import get_session_factory, init_engine
from app.services.embeddings import compute_embedding

# Complete coverage of all 9 coastal states and 4 coastal Union Territories of India
COASTAL_POINTS_SEED: list[dict[str, Any]] = [
    # 1. Gujarat (Arabian Sea)
    {"point_code": "GJ-KUTCH", "name": "Kutch / Gulf of Kutch", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 22.85, "longitude": 69.35, "zone_description": "Gulf of Kutch outer maritime zone"},
    {"point_code": "GJ-KANDLA", "name": "Kandla (Deendayal Port)", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 23.0333, "longitude": 70.2167, "zone_description": "Major port in Gulf of Kutch"},
    {"point_code": "GJ-MUNDRA", "name": "Mundra", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 22.74, "longitude": 69.71, "zone_description": "Kutch southern port & coast"},
    {"point_code": "GJ-JAMNAGAR", "name": "Jamnagar", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 22.4707, "longitude": 70.0577, "zone_description": "Saurashtra Gulf of Kutch coast"},
    {"point_code": "GJ-DWARKA", "name": "Dwarka / Okha", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 22.2442, "longitude": 68.9685, "zone_description": "Westernmost Saurashtra coast"},
    {"point_code": "GJ-PORBANDAR", "name": "Porbandar", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 21.6417, "longitude": 69.6293, "zone_description": "Saurashtra Arabian Sea coast"},
    {"point_code": "GJ-VERAVAL", "name": "Veraval", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 20.9077, "longitude": 70.3679, "zone_description": "Gir Somnath fishing harbour coast"},
    {"point_code": "GJ-KHAMBHAT", "name": "Gulf of Khambhat / Diu Border", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 21.12, "longitude": 71.75, "zone_description": "Bhavnagar / Gulf of Khambhat tidal coast"},
    {"point_code": "GJ-SURAT", "name": "Surat / Hazira", "state_ut": "Gujarat", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 21.1167, "longitude": 72.6333, "zone_description": "South Gujarat Gulf of Khambhat coast"},

    # 2. Maharashtra (Arabian Sea)
    {"point_code": "MH-DAHANU", "name": "Dahanu / Palghar", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 19.99, "longitude": 72.73, "zone_description": "North Konkan coast"},
    {"point_code": "MH-MUMBAI", "name": "Mumbai (Colaba / Worli)", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 18.9067, "longitude": 72.8147, "zone_description": "Greater Mumbai harbour & coast"},
    {"point_code": "MH-JNPT", "name": "Navi Mumbai / JNPT", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 18.9499, "longitude": 72.9512, "zone_description": "Nhava Sheva / Thane creek maritime zone"},
    {"point_code": "MH-ALIBAG", "name": "Alibag", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 18.6414, "longitude": 72.8722, "zone_description": "Raigad Konkan coast"},
    {"point_code": "MH-RATNAGIRI", "name": "Ratnagiri", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 16.9902, "longitude": 73.3120, "zone_description": "Central Konkan coast"},
    {"point_code": "MH-MALVAN", "name": "Malvan / Sindhudurg", "state_ut": "Maharashtra", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 16.0586, "longitude": 73.4622, "zone_description": "South Konkan marine sanctuary coast"},

    # 3. Goa (Arabian Sea)
    {"point_code": "GA-NORTH", "name": "North Goa / Panaji / Mormugao", "state_ut": "Goa", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 15.412, "longitude": 73.798, "zone_description": "Panaji-Mormugao port & North Goa beaches"},
    {"point_code": "GA-SOUTH", "name": "South Goa (Colva / Karwar Border)", "state_ut": "Goa", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 15.16, "longitude": 73.92, "zone_description": "South Goa coastal strip"},

    # 4. Karnataka (Arabian Sea)
    {"point_code": "KA-KARWAR", "name": "Karwar", "state_ut": "Karnataka", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 14.8136, "longitude": 74.1297, "zone_description": "Uttara Kannada northern coast"},
    {"point_code": "KA-HONNAVAR", "name": "Kumta / Honnavar", "state_ut": "Karnataka", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 14.2798, "longitude": 74.4439, "zone_description": "Central Uttara Kannada coast"},
    {"point_code": "KA-UDUPI", "name": "Udupi / Malpe", "state_ut": "Karnataka", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 13.3489, "longitude": 74.7037, "zone_description": "Malpe fishing harbour & Kaup coast"},
    {"point_code": "KA-MANGALURU", "name": "Mangaluru / New Mangalore", "state_ut": "Karnataka", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 12.9141, "longitude": 74.8065, "zone_description": "Dakshina Kannada major port & coast"},

    # 5. Kerala (Arabian Sea)
    {"point_code": "KL-KASARAGOD", "name": "Kasaragod", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 12.4996, "longitude": 74.9869, "zone_description": "North Malabar coast"},
    {"point_code": "KL-KANNUR", "name": "Kannur", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 11.8745, "longitude": 75.3704, "zone_description": "Kannur / Azhikkal coast"},
    {"point_code": "KL-KOZHIKODE", "name": "Kozhikode (Beypore)", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 11.2588, "longitude": 75.7804, "zone_description": "Kozhikode-Beypore fishing coast"},
    {"point_code": "KL-PONNANI", "name": "Malappuram / Ponnani", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 10.7677, "longitude": 75.9259, "zone_description": "Ponnani estuary coast"},
    {"point_code": "KL-THRISSUR", "name": "Thrissur (Chavakkad)", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 10.579, "longitude": 76.021, "zone_description": "Central Kerala coast"},
    {"point_code": "KL-KOCHI", "name": "Kochi (Fort Kochi / Vallarpadam)", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 9.9312, "longitude": 76.2673, "zone_description": "Kochi major port & Vembanad outlet"},
    {"point_code": "KL-ALAPPUZHA", "name": "Alappuzha", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 9.4981, "longitude": 76.3388, "zone_description": "Alappuzha sandy coast"},
    {"point_code": "KL-KOLLAM", "name": "Kollam (Neendakara)", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 8.8932, "longitude": 76.5714, "zone_description": "Neendakara fishing harbour coast"},
    {"point_code": "KL-TVM", "name": "Thiruvananthapuram / Vizhinjam", "state_ut": "Kerala", "territory_type": "state", "sea_basin": "Arabian Sea", "latitude": 8.3833, "longitude": 76.9833, "zone_description": "Vizhinjam deep-water port & South Kerala coast"},

    # 6. Tamil Nadu (Bay of Bengal / Indian Ocean)
    {"point_code": "TN-CHENNAI", "name": "Chennai (Marina / Ennore)", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 13.0827, "longitude": 80.2897, "zone_description": "North Tamil Nadu metro coast"},
    {"point_code": "TN-MAHABALIPURAM", "name": "Mahabalipuram", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 12.6208, "longitude": 80.1945, "zone_description": "Chengalpattu coast"},
    {"point_code": "TN-CUDDALORE", "name": "Cuddalore", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 11.748, "longitude": 79.7714, "zone_description": "Cuddalore port & Coromandel coast"},
    {"point_code": "TN-NAGAPATTINAM", "name": "Nagapattinam", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 10.7672, "longitude": 79.8449, "zone_description": "Cauvery delta coast"},
    {"point_code": "TN-RAMESHWARAM", "name": "Rameshwaram / Palk Bay", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 9.2876, "longitude": 79.3129, "zone_description": "Palk Bay & Gulf of Mannar island coast"},
    {"point_code": "TN-THOOTHUKUDI", "name": "Thoothukudi / Tuticorin", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 8.7642, "longitude": 78.1548, "zone_description": "Gulf of Mannar major port"},
    {"point_code": "TN-KANYAKUMARI", "name": "Kanyakumari", "state_ut": "Tamil Nadu", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 8.0883, "longitude": 77.5385, "zone_description": "Comorin confluence (Bay of Bengal & Arabian Sea)"},

    # 7. Andhra Pradesh (Bay of Bengal)
    {"point_code": "AP-NELLORE", "name": "Nellore / Krishnapatnam", "state_ut": "Andhra Pradesh", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 14.25, "longitude": 80.12, "zone_description": "South Andhra Krishnapatnam coast"},
    {"point_code": "AP-MACHILIPATNAM", "name": "Machilipatnam / Krishna Delta", "state_ut": "Andhra Pradesh", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 16.1875, "longitude": 81.1389, "zone_description": "Krishna river delta coast"},
    {"point_code": "AP-KAKINADA", "name": "Kakinada / Godavari Delta", "state_ut": "Andhra Pradesh", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 16.9891, "longitude": 82.2475, "zone_description": "Godavari delta & Kakinada deep-water port"},
    {"point_code": "AP-VISAKHAPATNAM", "name": "Visakhapatnam", "state_ut": "Andhra Pradesh", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 17.6868, "longitude": 83.2985, "zone_description": "North Andhra major port & coast"},
    {"point_code": "AP-SRIKAKULAM", "name": "Srikakulam (Kalingapatnam)", "state_ut": "Andhra Pradesh", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 18.338, "longitude": 84.124, "zone_description": "North coastal Andhra Kalingapatnam coast"},

    # 8. Odisha (Bay of Bengal)
    {"point_code": "OD-GOPALPUR", "name": "Gopalpur / Ganjam", "state_ut": "Odisha", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 19.258, "longitude": 84.906, "zone_description": "South Odisha Ganjam coast"},
    {"point_code": "OD-PURI", "name": "Puri", "state_ut": "Odisha", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 19.7983, "longitude": 85.8249, "zone_description": "Central Odisha Chilika-Puri coast"},
    {"point_code": "OD-PARADIP", "name": "Paradip", "state_ut": "Odisha", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 20.3166, "longitude": 86.6114, "zone_description": "Mahanadi delta major port"},
    {"point_code": "OD-BALASORE", "name": "Balasore / Chandipur", "state_ut": "Odisha", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 21.448, "longitude": 87.037, "zone_description": "North Odisha tidal coast"},

    # 9. West Bengal (Bay of Bengal)
    {"point_code": "WB-DIGHA", "name": "Digha / Mandarmani", "state_ut": "West Bengal", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 21.6266, "longitude": 87.5074, "zone_description": "Purba Medinipur coast"},
    {"point_code": "WB-SAGAR", "name": "Sagar Island / Sundarbans", "state_ut": "West Bengal", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 21.6525, "longitude": 88.0753, "zone_description": "Hooghly estuary & Sundarbans delta coast"},
    {"point_code": "WB-HALDIA", "name": "Haldia / South 24 Parganas", "state_ut": "West Bengal", "territory_type": "state", "sea_basin": "Bay of Bengal", "latitude": 22.0257, "longitude": 88.0583, "zone_description": "Haldia dock & South 24 Parganas coast"},

    # 10. Puducherry (UT)
    {"point_code": "PY-PUDUCHERRY", "name": "Puducherry Coast", "state_ut": "Puducherry", "territory_type": "ut", "sea_basin": "Bay of Bengal", "latitude": 11.934, "longitude": 79.835, "zone_description": "Puducherry Promenade & harbour coast"},
    {"point_code": "PY-KARAIKAL", "name": "Karaikal", "state_ut": "Puducherry", "territory_type": "ut", "sea_basin": "Bay of Bengal", "latitude": 10.9254, "longitude": 79.838, "zone_description": "Karaikal enclave coast"},
    {"point_code": "PY-YANAM", "name": "Yanam", "state_ut": "Puducherry", "territory_type": "ut", "sea_basin": "Bay of Bengal", "latitude": 16.7333, "longitude": 82.2167, "zone_description": "Godavari estuary enclave near Bay of Bengal"},
    {"point_code": "PY-MAHE", "name": "Mahe", "state_ut": "Puducherry", "territory_type": "ut", "sea_basin": "Arabian Sea", "latitude": 11.7011, "longitude": 75.5349, "zone_description": "Mahe Malabar coast enclave"},

    # 11. Andaman and Nicobar Islands (UT)
    {"point_code": "AN-PORTBLAIR", "name": "Port Blair / Sri Vijaya Puram", "state_ut": "Andaman and Nicobar Islands", "territory_type": "ut", "sea_basin": "Andaman Sea", "latitude": 11.6234, "longitude": 92.7265, "zone_description": "South Andaman harbour & capital coast"},
    {"point_code": "AN-NORTH", "name": "North & Middle Andaman (Diglipur / Mayabunder)", "state_ut": "Andaman and Nicobar Islands", "territory_type": "ut", "sea_basin": "Andaman Sea", "latitude": 12.91, "longitude": 92.9, "zone_description": "North & Middle Andaman coast"},
    {"point_code": "AN-NICOBAR", "name": "Nicobar (Car Nicobar / Campbell Bay)", "state_ut": "Andaman and Nicobar Islands", "territory_type": "ut", "sea_basin": "Andaman Sea", "latitude": 9.16, "longitude": 92.78, "zone_description": "Nicobar archipelago coast"},

    # 12. Lakshadweep (UT)
    {"point_code": "LD-KAVARATTI", "name": "Kavaratti", "state_ut": "Lakshadweep", "territory_type": "ut", "sea_basin": "Lakshadweep Sea", "latitude": 10.5669, "longitude": 72.642, "zone_description": "Lakshadweep capital atoll lagoon"},
    {"point_code": "LD-AGATTI", "name": "Agatti", "state_ut": "Lakshadweep", "territory_type": "ut", "sea_basin": "Lakshadweep Sea", "latitude": 10.856, "longitude": 72.194, "zone_description": "Agatti island airstrip & lagoon"},
    {"point_code": "LD-MINICOY", "name": "Minicoy", "state_ut": "Lakshadweep", "territory_type": "ut", "sea_basin": "Lakshadweep Sea", "latitude": 8.2833, "longitude": 73.05, "zone_description": "Southernmost Lakshadweep atoll"},

    # 13. Dadra and Nagar Haveli and Daman and Diu (UT)
    {"point_code": "DN-DAMAN", "name": "Daman", "state_ut": "Dadra and Nagar Haveli and Daman and Diu", "territory_type": "ut", "sea_basin": "Arabian Sea", "latitude": 20.3974, "longitude": 72.8328, "zone_description": "Daman Gulf of Khambhat coast"},
    {"point_code": "DN-DIU", "name": "Diu", "state_ut": "Dadra and Nagar Haveli and Daman and Diu", "territory_type": "ut", "sea_basin": "Arabian Sea", "latitude": 20.7144, "longitude": 70.9874, "zone_description": "Diu island Saurashtra coast"},
]


def _build_alerts_seed(now: datetime) -> list[dict[str, Any]]:
    valid_until = now + timedelta(hours=24)
    return [
        {
            "alert_code": "INCOIS-GJ-VERAVAL-01",
            "point_code": "GJ-VERAVAL",
            "alert_type": "squally_weather",
            "severity": "Yellow",
            "headline": "Squally winds 40-50 km/h off Saurashtra & Veraval coast",
            "description": "Moderate swell waves (1.8-2.4 m) and gusty winds expected along Veraval, Porbandar, and Dwarka coastal waters over the next 24 hours.",
            "wave_height_m": 2.2,
            "wind_gust_kmh": 48.0,
            "fishermen_advisory": "Small country crafts advised caution; verify harbour flags before venturing beyond 15 nautical miles.",
            "source": "IMD / INCOIS Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-GJ-KANDLA-02",
            "point_code": "GJ-KANDLA",
            "alert_type": "coastal_advisory",
            "severity": "Yellow",
            "headline": "High tidal surge & gusty crosswinds in Gulf of Kutch",
            "description": "Spring tide amplification with 42 km/h westerly gusts near Kandla and Mundra port channels.",
            "wave_height_m": 1.9,
            "wind_gust_kmh": 42.0,
            "fishermen_advisory": "Monitor harbour tide schedules and secure moorings along Gulf of Kutch creeks.",
            "source": "IMD / INCOIS Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-MH-MUMBAI-01",
            "point_code": "MH-MUMBAI",
            "alert_type": "high_wave",
            "severity": "Yellow",
            "headline": "High wave watch (2.0-2.6 m) along Konkan & Mumbai coast",
            "description": "Arabian Sea swell reaching 2.4 m along Mumbai, Alibag, and Ratnagiri beaches during high tide windows.",
            "wave_height_m": 2.4,
            "wind_gust_kmh": 40.0,
            "fishermen_advisory": "Small fishing boats advised not to anchor in shallow surf zones during high tide.",
            "source": "INCOIS High Wave Watch (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-GA-NORTH-01",
            "point_code": "GA-NORTH",
            "alert_type": "coastal_advisory",
            "severity": "Green",
            "headline": "Normal sea state with moderate swell (1.4 m) off Goa coast",
            "description": "Gentle to moderate westerly breeze near Panaji, Mormugao, and South Goa shores.",
            "wave_height_m": 1.4,
            "wind_gust_kmh": 28.0,
            "fishermen_advisory": "Routine coastal fishing operations permitted with standard life-jacket precautions.",
            "source": "INCOIS Sea State Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-KA-MANGALURU-01",
            "point_code": "KA-MANGALURU",
            "alert_type": "high_wave",
            "severity": "Yellow",
            "headline": "Swell surge & rough surf along Dakshina Kannada and Udupi coast",
            "description": "Waves 1.8-2.3 m and squally gusts up to 44 km/h forecast near Mangaluru, Malpe, and Karwar.",
            "wave_height_m": 2.3,
            "wind_gust_kmh": 44.0,
            "fishermen_advisory": "Small boats keep close to Malpe/Mangaluru breakwaters and track IMD coastal bulletins.",
            "source": "IMD / INCOIS Karnataka Coast Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-KL-KOCHI-01",
            "point_code": "KL-KOCHI",
            "alert_type": "fisherman_warning",
            "severity": "Orange",
            "headline": "Orange squally weather & swell alert off Kerala coast",
            "description": "Rough sea conditions with 2.7 m swell waves and 52 km/h wind gusts expected off Kochi, Alappuzha, and Kozhikode.",
            "wave_height_m": 2.7,
            "wind_gust_kmh": 52.0,
            "fishermen_advisory": "Fishermen advised NOT to venture into deep sea off Kerala-Lakshadweep waters for next 24 hours.",
            "source": "IMD / INCOIS Kerala Marine Warning (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-TN-CHENNAI-01",
            "point_code": "TN-CHENNAI",
            "alert_type": "squally_weather",
            "severity": "Orange",
            "headline": "Low-pressure trough brings squally winds & heavy showers to Tamil Nadu coast",
            "description": "Gusty winds 45-55 km/h and 2.8 m waves off Chennai, Cuddalore, and Nagapattinam coast in Bay of Bengal.",
            "wave_height_m": 2.8,
            "wind_gust_kmh": 55.0,
            "fishermen_advisory": "Fishermen advised not to venture into Southwest Bay of Bengal off Tamil Nadu and Puducherry coasts.",
            "source": "IMD RSMC Chennai Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-TN-RAMESHWARAM-02",
            "point_code": "TN-RAMESHWARAM",
            "alert_type": "fisherman_warning",
            "severity": "Yellow",
            "headline": "Strong surface winds in Gulf of Mannar & Palk Bay",
            "description": "Northeasterly winds 40-48 km/h and choppy waters near Rameshwaram and Thoothukudi.",
            "wave_height_m": 2.1,
            "wind_gust_kmh": 48.0,
            "fishermen_advisory": "Small mechanised and country boats exercise caution in Palk Strait and Gulf of Mannar.",
            "source": "IMD Chennai Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-AP-VIZAG-01",
            "point_code": "AP-VISAKHAPATNAM",
            "alert_type": "cyclone_watch",
            "severity": "Orange",
            "headline": "Depression watch in Westcentral Bay of Bengal off Andhra coast",
            "description": "Squally winds 50-60 km/h and 3.0 m sea waves forecast off Visakhapatnam, Kakinada, and Machilipatnam.",
            "wave_height_m": 3.0,
            "wind_gust_kmh": 58.0,
            "fishermen_advisory": "Total suspension of deep-sea fishing off North & Central Andhra Pradesh coast advised.",
            "source": "IMD Cyclone Warning Centre Visakhapatnam (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-OD-PARADIP-01",
            "point_code": "OD-PARADIP",
            "alert_type": "high_wave",
            "severity": "Orange",
            "headline": "Rough sea & storm surge watch along Odisha coast (Paradip-Puri)",
            "description": "High waves up to 3.1 m and wind gusts 54 km/h along Paradip, Puri, and Gopalpur coastal belt.",
            "wave_height_m": 3.1,
            "wind_gust_kmh": 54.0,
            "fishermen_advisory": "Fishermen advised to stay ashore and keep vessels moored safely at Paradip and Dhamra harbours.",
            "source": "IMD Bhubaneswar / INCOIS Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-WB-SAGAR-01",
            "point_code": "WB-SAGAR",
            "alert_type": "squally_weather",
            "severity": "Yellow",
            "headline": "Squally weather & high tide surge warning for Sundarbans and Digha",
            "description": "Gusty winds 45 km/h and 2.2 m waves along Sagar Island, Haldia, and Digha beaches.",
            "wave_height_m": 2.2,
            "wind_gust_kmh": 45.0,
            "fishermen_advisory": "Avoid shallow sandbars near Hooghly estuary during peak tide; follow West Bengal coastal police signals.",
            "source": "IMD Alipore Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-PY-PUDUCHERRY-01",
            "point_code": "PY-PUDUCHERRY",
            "alert_type": "squally_weather",
            "severity": "Orange",
            "headline": "Coastal squall & heavy rain alert for Puducherry and Karaikal",
            "description": "Bay of Bengal trough bringing 50 km/h coastal gusts and 2.6 m waves along Puducherry and Karaikal.",
            "wave_height_m": 2.6,
            "wind_gust_kmh": 50.0,
            "fishermen_advisory": "Fishermen in Puducherry and Karaikal advised not to venture into sea for 24 hours.",
            "source": "IMD Puducherry / Chennai Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-AN-PORTBLAIR-01",
            "point_code": "AN-PORTBLAIR",
            "alert_type": "squally_weather",
            "severity": "Yellow",
            "headline": "Squally winds & thundershowers over Andaman Sea",
            "description": "Gusty winds 40-48 km/h and 2.4 m swell near Port Blair (Sri Vijaya Puram) and Nicobar islands.",
            "wave_height_m": 2.4,
            "wind_gust_kmh": 48.0,
            "fishermen_advisory": "Inter-island ferries and fishing boats follow Directorate of Shipping Services advisories.",
            "source": "IMD Port Blair Marine Bulletin (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-LD-KAVARATTI-01",
            "point_code": "LD-KAVARATTI",
            "alert_type": "high_wave",
            "severity": "Yellow",
            "headline": "Moderate swell surge around Kavaratti, Agatti, and Minicoy lagoons",
            "description": "Arabian Sea swell 2.1-2.5 m affecting Lakshadweep reefs and outer passages.",
            "wave_height_m": 2.3,
            "wind_gust_kmh": 42.0,
            "fishermen_advisory": "Exercise caution at reef entry channels around Kavaratti, Agatti, and Minicoy.",
            "source": "INCOIS Lakshadweep Advisory (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "alert_code": "INCOIS-DN-DIU-01",
            "point_code": "DN-DIU",
            "alert_type": "coastal_advisory",
            "severity": "Yellow",
            "headline": "Gusty coastal winds near Diu and Daman",
            "description": "Winds 38-44 km/h and 1.9 m swell along Diu and Daman coast in Gulf of Khambhat.",
            "wave_height_m": 1.9,
            "wind_gust_kmh": 44.0,
            "fishermen_advisory": "Small fishing vessels near Diu and Daman advised caution beyond 10 nautical miles.",
            "source": "IMD / INCOIS West Coast Advisory (Seeded Reference)",
            "issued_at": now,
            "valid_until": valid_until,
        },
    ]


def _build_bulletins_seed(now: datetime) -> list[dict[str, Any]]:
    valid_until = now + timedelta(days=3)
    return [
        {
            "bulletin_code": "IMD-BAY-CYCLONE-2026-01",
            "title": "Bay of Bengal Depression & Coastal Squall Bulletin",
            "source": "IMD National Weather Forecasting Centre (Seeded Reference)",
            "category": "cyclone",
            "severity": "orange",
            "region": "East Coast of India (Tamil Nadu, Puducherry, Andhra Pradesh, Odisha)",
            "state_ut": "Andhra Pradesh",
            "sea_basin": "Bay of Bengal",
            "content": "A well-marked low-pressure system over Southwest and adjoining Westcentral Bay of Bengal is bringing squally winds 45-60 km/h and rough seas off Chennai, Puducherry, Nellore, Visakhapatnam, and Paradip. Fishermen are advised not to venture into deep sea. Coastal farmers should ensure drainage channels in paddy fields are clear.",
            "tags": ["cyclone", "bay of bengal", "chennai", "visakhapatnam", "paradip", "puducherry", "fisherman", "rain"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "INCOIS-WESTCOAST-SWELL-02",
            "title": "INCOIS Arabian Sea Swell & High Wave Advisory",
            "source": "INCOIS Ocean State Forecast (Seeded Reference)",
            "category": "marine",
            "severity": "orange",
            "region": "West Coast of India (Kerala, Karnataka, Goa, Maharashtra, Gujarat, Lakshadweep)",
            "state_ut": "Kerala",
            "sea_basin": "Arabian Sea",
            "content": "Swell waves of 2.0-2.7 m are forecast along Kerala (Kochi, Kozhikode, Thiruvananthapuram), Karnataka (Mangaluru, Udupi, Karwar), Goa, Mumbai, and Veraval coasts. Orange fisherman warning active off Kerala; Yellow high-wave watch along Konkan and Saurashtra.",
            "tags": ["incois", "arabian sea", "kerala", "kochi", "karnataka", "mangaluru", "mumbai", "goa", "gujarat", "lakshadweep", "wave"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "IMD-KARNATAKA-AGRO-03",
            "title": "South Interior Karnataka & Bengaluru Agromet & Commuter Advisory",
            "source": "IMD Bengaluru / GKVK Agromet (Seeded Reference)",
            "category": "heavy_rain",
            "severity": "yellow",
            "region": "Bengaluru, Mysuru, Mandya, Hassan, Tumakuru",
            "state_ut": "Karnataka",
            "sea_basin": None,
            "content": "Evening thundershowers and moderate winds may affect Bengaluru and Mysuru commuters. Farmers are advised to delay foliar pesticide or fertilizer spraying when rain probability exceeds 50% or wind speed exceeds 15 km/h, and protect harvested ragi and pulses under waterproof tarpaulins.",
            "tags": ["bengaluru", "bangalore", "mysuru", "karnataka", "farmer", "pesticide", "spraying", "commuter", "rain"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "IMD-DELHI-NCR-AQI-04",
            "title": "Delhi NCR & Indo-Gangetic Air Quality and Fog Advisory",
            "source": "CPCB / SAFAR / IMD Delhi (Seeded Reference)",
            "category": "aqi",
            "severity": "orange",
            "region": "Delhi, Noida, Gurugram, Lucknow, Jaipur",
            "state_ut": "Delhi",
            "sea_basin": None,
            "content": "Calm surface winds and morning inversion conditions in Delhi NCR trap particulate matter, elevating PM2.5 and AQI into Poor to Very Poor ranges. Students and commuters should wear N95 masks during morning travel, avoid strenuous outdoor sports when US AQI exceeds 150, and check visibility before highway travel.",
            "tags": ["delhi", "aqi", "pm2.5", "fog", "student", "commuter", "jaipur", "lucknow", "air quality"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "IMD-DECCAN-AGRO-05",
            "title": "Maharashtra & Telangana Agricultural Weather Bulletin",
            "source": "IMD Pune / Hyderabad Agromet (Seeded Reference)",
            "category": "general",
            "severity": "green",
            "region": "Pune, Nashik, Nagpur, Hyderabad, Warangal",
            "state_ut": "Maharashtra",
            "sea_basin": None,
            "content": "Generally dry to partly cloudy weather over Pune and Hyderabad plateaus favors scheduled irrigation during early morning or evening hours to reduce evaporation. Avoid spraying chemicals during afternoon gusts.",
            "tags": ["pune", "hyderabad", "telangana", "maharashtra", "farmer", "irrigation", "spraying"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "IMD-EAST-COAST-FISHERMAN-06",
            "title": "Sundarbans, Odisha & Andaman Marine Safety Bulletin",
            "source": "IMD Kolkata / Bhubaneswar / Port Blair (Seeded Reference)",
            "category": "marine",
            "severity": "yellow",
            "region": "West Bengal (Digha, Sagar Island, Haldia), Odisha (Balasore, Paradip, Puri, Gopalpur), Andaman & Nicobar",
            "state_ut": "Odisha",
            "sea_basin": "Bay of Bengal",
            "content": "Moderate to rough sea conditions along North Bay of Bengal and Andaman Sea. Small vessel operators in Sundarbans, Digha, Paradip, and Port Blair should carry VHF/emergency beacons and track IMD marine updates every 6 hours.",
            "tags": ["odisha", "west bengal", "digha", "sagar island", "sundarbans", "haldia", "andaman", "port blair", "fisherman"],
            "issued_at": now,
            "valid_until": valid_until,
        },
        {
            "bulletin_code": "IMD-GUJARAT-DAMAN-COAST-07",
            "title": "Gujarat & Daman-Diu Coastal Wind & Port Advisory",
            "source": "IMD Ahmedabad Marine Division (Seeded Reference)",
            "category": "marine",
            "severity": "yellow",
            "region": "Kandla, Mundra, Jamnagar, Dwarka, Porbandar, Veraval, Surat, Daman, Diu",
            "state_ut": "Gujarat",
            "sea_basin": "Arabian Sea",
            "content": "Moderate westerly to northwesterly surface winds 35-48 km/h across Gulf of Kutch, Saurashtra coast, and Gulf of Khambhat (Surat, Daman, Diu). Coastal salt-pan workers and fishermen should watch tidal surges.",
            "tags": ["gujarat", "kandla", "mundra", "dwarka", "porbandar", "veraval", "surat", "daman", "diu", "kutch"],
            "issued_at": now,
            "valid_until": valid_until,
        },
    ]


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently seed coastal points, coastal alerts, and official bulletins."""
    now = datetime.now(timezone.utc)
    points_added = 0
    alerts_added = 0
    bulletins_added = 0

    point_map: dict[str, CoastalPoint] = {}
    existing_points = db.execute(select(CoastalPoint)).scalars().all()
    for p in existing_points:
        point_map[p.point_code] = p

    for item in COASTAL_POINTS_SEED:
        if item["point_code"] not in point_map:
            cp = CoastalPoint(**item)
            db.add(cp)
            db.flush()
            point_map[cp.point_code] = cp
            points_added += 1

    existing_alert_codes = set(
        db.execute(select(CoastalAlert.alert_code)).scalars().all()
    )
    for alert in _build_alerts_seed(now):
        if alert["alert_code"] not in existing_alert_codes:
            cp = point_map[alert["point_code"]]
            ca = CoastalAlert(
                alert_code=alert["alert_code"],
                coastal_point_id=cp.id,
                state_ut=cp.state_ut,
                sea_basin=cp.sea_basin,
                alert_type=alert["alert_type"],
                severity=alert["severity"],
                headline=alert["headline"],
                description=alert["description"],
                wave_height_m=alert["wave_height_m"],
                wind_gust_kmh=alert["wind_gust_kmh"],
                fishermen_advisory=alert["fishermen_advisory"],
                source=alert["source"],
                source_mode="seeded_official",
                issued_at=alert["issued_at"],
                valid_until=alert["valid_until"],
                is_active=True,
            )
            db.add(ca)
            alerts_added += 1

    existing_bulletin_codes = set(
        db.execute(select(OfficialBulletin.bulletin_code)).scalars().all()
    )
    for b in _build_bulletins_seed(now):
        if b["bulletin_code"] not in existing_bulletin_codes:
            text_for_vec = f"{b['title']} {b['region']} {b['category']} {' '.join(b['tags'])} {b['content']}"
            ob = OfficialBulletin(
                bulletin_code=b["bulletin_code"],
                title=b["title"],
                source=b["source"],
                category=b["category"],
                severity=b["severity"],
                region=b["region"],
                state_ut=b["state_ut"],
                sea_basin=b["sea_basin"],
                content=b["content"],
                tags=b["tags"],
                embedding_json=compute_embedding(text_for_vec),
                issued_at=b["issued_at"],
                valid_until=b["valid_until"],
                is_active=True,
            )
            db.add(ob)
            bulletins_added += 1

    db.commit()
    return {
        "coastal_points_added": points_added,
        "coastal_points_total": len(point_map),
        "coastal_alerts_added": alerts_added,
        "bulletins_added": bulletins_added,
    }


def main() -> None:
    """CLI entrypoint to initialize DB schema and seed WeatherGPT data."""
    init_engine()
    factory = get_session_factory()
    with factory() as db:
        summary = seed_database(db)
    print(f"WeatherGPT DB seed complete: {summary}")


if __name__ == "__main__":
    main()
