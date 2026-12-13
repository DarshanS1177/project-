"""Geocoding service for Indian inland cities, coastal towns, states, and coordinates."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException

import httpx

from app.core.config import get_settings
from app.db.seed import COASTAL_POINTS_SEED
from app.services.cache import geocode_cache

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GeoLocation:
    name: str
    latitude: float
    longitude: float
    state_ut: Optional[str] = None
    source: str = "built_in_gazetteer"


# Curated Indian inland & metro cities + aliases (including Hindi/Kannada spellings)
INDIAN_GAZETTEER: dict[str, GeoLocation] = {
    "bengaluru": GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka"),
    "bangalore": GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka"),
    "ಬೆಂಗಳೂರು": GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka"),
    "ಬೆಂಗಳೂರ": GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka"),
    "बेंगलुरु": GeoLocation("Bengaluru", 12.9716, 77.5946, "Karnataka"),
    "mysuru": GeoLocation("Mysuru", 12.2958, 76.6394, "Karnataka"),
    "mysore": GeoLocation("Mysuru", 12.2958, 76.6394, "Karnataka"),
    "ಮೈಸೂರು": GeoLocation("Mysuru", 12.2958, 76.6394, "Karnataka"),
    "ಮೈಸೂರ": GeoLocation("Mysuru", 12.2958, 76.6394, "Karnataka"),
    "hyderabad": GeoLocation("Hyderabad", 17.3850, 78.4867, "Telangana"),
    "हैदराबाद": GeoLocation("Hyderabad", 17.3850, 78.4867, "Telangana"),
    "pune": GeoLocation("Pune", 18.5204, 73.8567, "Maharashtra"),
    "पुणे": GeoLocation("Pune", 18.5204, 73.8567, "Maharashtra"),
    "jaipur": GeoLocation("Jaipur", 26.9124, 75.7873, "Rajasthan"),
    "जयपुर": GeoLocation("Jaipur", 26.9124, 75.7873, "Rajasthan"),
    "delhi": GeoLocation("Delhi", 28.6139, 77.2090, "Delhi"),
    "new delhi": GeoLocation("New Delhi", 28.6139, 77.2090, "Delhi"),
    "दिल्ली": GeoLocation("Delhi", 28.6139, 77.2090, "Delhi"),
    "lucknow": GeoLocation("Lucknow", 26.8467, 80.9462, "Uttar Pradesh"),
    "लखनऊ": GeoLocation("Lucknow", 26.8467, 80.9462, "Uttar Pradesh"),
    "nagpur": GeoLocation("Nagpur", 21.1458, 79.0882, "Maharashtra"),
    "bhopal": GeoLocation("Bhopal", 23.2599, 77.4126, "Madhya Pradesh"),
    "indore": GeoLocation("Indore", 22.7196, 75.8577, "Madhya Pradesh"),
    "patna": GeoLocation("Patna", 25.5941, 85.1376, "Bihar"),
    "ahmedabad": GeoLocation("Ahmedabad", 23.0225, 72.5714, "Gujarat"),
    "अहमदाबाद": GeoLocation("Ahmedabad", 23.0225, 72.5714, "Gujarat"),
    "kolkata": GeoLocation("Kolkata", 22.5726, 88.3639, "West Bengal"),
    "कोलकाता": GeoLocation("Kolkata", 22.5726, 88.3639, "West Bengal"),
    "bhubaneswar": GeoLocation("Bhubaneswar", 20.2961, 85.8245, "Odisha"),
    "vijayawada": GeoLocation("Vijayawada", 16.5062, 80.6480, "Andhra Pradesh"),
    "madurai": GeoLocation("Madurai", 9.9252, 78.1198, "Tamil Nadu"),
    "coimbatore": GeoLocation("Coimbatore", 11.0168, 76.9558, "Tamil Nadu"),
    "guwahati": GeoLocation("Guwahati", 26.1445, 91.7362, "Assam"),
    "chandigarh": GeoLocation("Chandigarh", 30.7333, 76.7794, "Chandigarh"),
    "shimla": GeoLocation("Shimla", 31.1048, 77.1734, "Himachal Pradesh"),
    "varanasi": GeoLocation("Varanasi", 25.3176, 82.9739, "Uttar Pradesh"),
    "mandya": GeoLocation("Mandya", 12.5218, 76.8951, "Karnataka"),
    "hubballi": GeoLocation("Hubballi", 15.3647, 75.1240, "Karnataka"),
    "hubli": GeoLocation("Hubballi", 15.3647, 75.1240, "Karnataka"),
    "belagavi": GeoLocation("Belagavi", 15.8497, 74.4977, "Karnataka"),
    "nashik": GeoLocation("Nashik", 19.9975, 73.7898, "Maharashtra"),
    "rajkot": GeoLocation("Rajkot", 22.3039, 70.8022, "Gujarat"),
    "vadodara": GeoLocation("Vadodara", 22.3072, 73.1812, "Gujarat"),
    "surat": GeoLocation("Surat", 21.1702, 72.8311, "Gujarat"),
    "tirupati": GeoLocation("Tirupati", 13.6288, 79.4192, "Andhra Pradesh"),
    "salem": GeoLocation("Salem", 11.6643, 78.1460, "Tamil Nadu"),
    "kozhikode": GeoLocation("Kozhikode", 11.2588, 75.7804, "Kerala"),
    "thrissur": GeoLocation("Thrissur", 10.5276, 76.2144, "Kerala"),
    "leh": GeoLocation("Leh", 34.1526, 77.5771, "Ladakh"),
    "srinagar": GeoLocation("Srinagar", 34.0837, 74.7973, "Jammu and Kashmir"),
    "jammu": GeoLocation("Jammu", 32.7266, 74.8570, "Jammu and Kashmir"),
    "manali": GeoLocation("Manali", 32.2432, 77.1892, "Himachal Pradesh"),
    "dehradun": GeoLocation("Dehradun", 30.3165, 78.0322, "Uttarakhand"),
    "amritsar": GeoLocation("Amritsar", 31.6340, 74.8723, "Punjab"),
    "jodhpur": GeoLocation("Jodhpur", 26.2389, 73.0243, "Rajasthan"),
    "udaipur": GeoLocation("Udaipur", 24.5854, 73.7125, "Rajasthan"),
    "ranchi": GeoLocation("Ranchi", 23.3441, 85.3096, "Jharkhand"),
    "raipur": GeoLocation("Raipur", 21.2514, 81.6296, "Chhattisgarh"),
    "gangtok": GeoLocation("Gangtok", 27.3314, 88.6138, "Sikkim"),
    "shillong": GeoLocation("Shillong", 25.5788, 91.8933, "Meghalaya"),
    "imphal": GeoLocation("Imphal", 24.8170, 93.9368, "Manipur"),
    "ooty": GeoLocation("Ooty", 11.4102, 76.6950, "Tamil Nadu"),
    "munnar": GeoLocation("Munnar", 10.0889, 77.0595, "Kerala"),
    "darjeeling": GeoLocation("Darjeeling", 27.0410, 88.2663, "West Bengal"),
    # Coastal aliases
    "mangalore": GeoLocation("Mangaluru", 12.9141, 74.8065, "Karnataka"),
    "ಮಂಗಳೂರು": GeoLocation("Mangaluru", 12.9141, 74.8065, "Karnataka"),
    "udupi": GeoLocation("Udupi / Malpe", 13.3489, 74.7037, "Karnataka"),
    "ಉಡುಪಿ": GeoLocation("Udupi / Malpe", 13.3489, 74.7037, "Karnataka"),
    "mumbai": GeoLocation("Mumbai", 18.9067, 72.8147, "Maharashtra"),
    "मुंबई": GeoLocation("Mumbai", 18.9067, 72.8147, "Maharashtra"),
    "chennai": GeoLocation("Chennai", 13.0827, 80.2897, "Tamil Nadu"),
    "चेन्नई": GeoLocation("Chennai", 13.0827, 80.2897, "Tamil Nadu"),
    "kochi": GeoLocation("Kochi", 9.9312, 76.2673, "Kerala"),
    "कोच्चि": GeoLocation("Kochi", 9.9312, 76.2673, "Kerala"),
    "visakhapatnam": GeoLocation("Visakhapatnam", 17.6868, 83.2985, "Andhra Pradesh"),
    "vizag": GeoLocation("Visakhapatnam", 17.6868, 83.2985, "Andhra Pradesh"),
    "port blair": GeoLocation("Port Blair / Sri Vijaya Puram", 11.6234, 92.7265, "Andaman and Nicobar Islands"),
    "sri vijaya puram": GeoLocation("Port Blair / Sri Vijaya Puram", 11.6234, 92.7265, "Andaman and Nicobar Islands"),
    "goa": GeoLocation("North Goa / Panaji / Mormugao", 15.412, 73.798, "Goa"),
    "गोवा": GeoLocation("North Goa / Panaji / Mormugao", 15.412, 73.798, "Goa"),
    "ಗೋವಾ": GeoLocation("North Goa / Panaji / Mormugao", 15.412, 73.798, "Goa"),
    "panaji": GeoLocation("North Goa / Panaji / Mormugao", 15.412, 73.798, "Goa"),
    "ಪಣಜಿ": GeoLocation("North Goa / Panaji / Mormugao", 15.412, 73.798, "Goa"),
    "puducherry": GeoLocation("Puducherry Coast", 11.934, 79.835, "Puducherry"),
    "pondicherry": GeoLocation("Puducherry Coast", 11.934, 79.835, "Puducherry"),
    "tuticorin": GeoLocation("Thoothukudi / Tuticorin", 8.7642, 78.1548, "Tamil Nadu"),
    "trivandrum": GeoLocation("Thiruvananthapuram / Vizhinjam", 8.3833, 76.9833, "Kerala"),
    "thiruvananthapuram": GeoLocation("Thiruvananthapuram / Vizhinjam", 8.3833, 76.9833, "Kerala"),
    "sundarbans": GeoLocation("Sagar Island / Sundarbans", 21.6525, 88.0753, "West Bengal"),
    "kutch": GeoLocation("Kutch / Gulf of Kutch", 22.85, 69.35, "Gujarat"),
    "lakshadweep": GeoLocation("Kavaratti", 10.5669, 72.642, "Lakshadweep"),
    "andaman": GeoLocation("Port Blair / Sri Vijaya Puram", 11.6234, 92.7265, "Andaman and Nicobar Islands"),
    "nicobar": GeoLocation("Nicobar (Car Nicobar / Campbell Bay)", 9.16, 92.78, "Andaman and Nicobar Islands"),
    "odisha": GeoLocation("Puri", 19.7983, 85.8249, "Odisha"),
    "kerala": GeoLocation("Kochi", 9.9312, 76.2673, "Kerala"),
    "gujarat": GeoLocation("Veraval", 20.9077, 70.3679, "Gujarat"),
    "daman": GeoLocation("Daman", 20.3974, 72.8328, "Dadra and Nagar Haveli and Daman and Diu"),
    "diu": GeoLocation("Diu", 20.7144, 70.9874, "Dadra and Nagar Haveli and Daman and Diu"),
    "daman and diu": GeoLocation("Daman", 20.3974, 72.8328, "Dadra and Nagar Haveli and Daman and Diu"),
}

# Add every seeded coastal point to lookup map automatically
for _cp in COASTAL_POINTS_SEED:
    _full = _cp["name"].lower()
    _loc = GeoLocation(_cp["name"], _cp["latitude"], _cp["longitude"], _cp["state_ut"], "coastal_seed")
    INDIAN_GAZETTEER.setdefault(_full, _loc)
    for _part in _full.split("/"):
        _clean = _part.split("(")[0].strip()
        if len(_clean) >= 3:
            INDIAN_GAZETTEER.setdefault(_clean, _loc)


async def geocode_location(
    location: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> GeoLocation:
    """Resolve location name or coordinates into a GeoLocation."""
    if lat is not None and lon is not None:
        label = location.strip() if location and location.strip() else f"{lat:.4f}, {lon:.4f}"
        return GeoLocation(label, float(lat), float(lon), None, "coordinates")

    query = (location or "").strip()
    if not query:
        return INDIAN_GAZETTEER["bengaluru"]

    normalized = query.lower()
    if normalized in INDIAN_GAZETTEER:
        return INDIAN_GAZETTEER[normalized]

    # Substring match across gazetteer keys (longest match wins)
    matches = [k for k in INDIAN_GAZETTEER if k in normalized]
    if matches:
        best_key = max(matches, key=len)
        return INDIAN_GAZETTEER[best_key]

    cached, _ = geocode_cache.get(f"geo:{normalized}")
    if cached is not None:
        return cached

    # Live Open-Meteo Geocoding API lookup
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": query, "count": 5, "language": "en", "format": "json"},
            )
            if resp.status_code == 200:
                results = resp.json().get("results") or []
                if results:
                    indian = [r for r in results if str(r.get("country_code", "")).upper() == "IN"]
                    top = indian[0] if indian else results[0]
                    loc = GeoLocation(
                        name=top.get("name", query),
                        latitude=float(top["latitude"]),
                        longitude=float(top["longitude"]),
                        state_ut=top.get("admin1"),
                        source="open_meteo_geocoding",
                    )
                    geocode_cache.set(f"geo:{normalized}", loc)
                    return loc
    except Exception as exc:
        logger.debug("Open-Meteo geocoding failed for %r: %s", query, exc)

    # Avoid silently returning Bengaluru for an unknown location.
    raise HTTPException(status_code=404, detail=f"Location '{query}' could not be found. Check the spelling or provide a nearby known city.")
