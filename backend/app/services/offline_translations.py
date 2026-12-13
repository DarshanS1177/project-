"""Offline (no API key, no internet) Hindi + Kannada wording for the fixed farming-advisory phrases.

Keys are the exact English strings produced by ``spatial_weather.build_farming_advisory``.
Anything not listed here (e.g. the long per-crop calendar sentences) can be translated through
the free, keyless MyMemory service.
"""
from __future__ import annotations

OFFLINE_LANGS = ("hi", "kn")

# English -> {lang: text}
OFFLINE: dict[str, dict[str, str]] = {
    # ---- activity names ----
    "Irrigation": {"hi": "सिंचाई", "kn": "ನೀರಾವರಿ"},
    "Spraying": {"hi": "छिड़काव", "kn": "ಸಿಂಪಡಣೆ"},
    "Harvesting": {"hi": "कटाई", "kn": "ಕೊಯ್ಲು"},
    "Temperature stress": {"hi": "तापमान का दबाव", "kn": "ತಾಪಮಾನ ಒತ್ತಡ"},
    # ---- activity advice ----
    "Rain is likely or recent rainfall is recorded. Check field moisture and drainage before irrigating.": {
        "hi": "बारिश की संभावना है या हाल में बारिश दर्ज हुई है। सिंचाई से पहले खेत की नमी और जल निकासी जाँच लें।",
        "kn": "ಮಳೆಯ ಸಾಧ್ಯತೆ ಇದೆ ಅಥವಾ ಇತ್ತೀಚೆಗೆ ಮಳೆ ದಾಖಲಾಗಿದೆ. ನೀರಾವರಿ ಮಾಡುವ ಮೊದಲು ಹೊಲದ ತೇವಾಂಶ ಮತ್ತು ನೀರು ಹರಿದುಹೋಗುವ ವ್ಯವಸ್ಥೆಯನ್ನು ಪರಿಶೀಲಿಸಿ.",
    },
    "Check soil moisture 5–10 cm below the surface before irrigating; do not irrigate by forecast alone.": {
        "hi": "सिंचाई से पहले सतह से 5–10 सेमी नीचे मिट्टी की नमी जाँचें; केवल पूर्वानुमान देखकर सिंचाई न करें।",
        "kn": "ನೀರಾವರಿ ಮಾಡುವ ಮೊದಲು ಮೇಲ್ಮೈಯಿಂದ 5–10 ಸೆಂ.ಮೀ ಕೆಳಗಿನ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಪರಿಶೀಲಿಸಿ; ಮುನ್ಸೂಚನೆಯನ್ನು ಮಾತ್ರ ನೋಡಿ ನೀರಾವರಿ ಮಾಡಬೇಡಿ.",
    },
    "Avoid spraying in rain or strong wind. Wait for a dry, calm period and follow the pesticide label.": {
        "hi": "बारिश या तेज हवा में छिड़काव न करें। सूखे और शांत मौसम की प्रतीक्षा करें और कीटनाशक के लेबल का पालन करें।",
        "kn": "ಮಳೆ ಅಥವಾ ಬಲವಾದ ಗಾಳಿ ಇರುವಾಗ ಸಿಂಪಡಣೆ ಮಾಡಬೇಡಿ. ಒಣ ಮತ್ತು ಶಾಂತ ಹವಾಮಾನಕ್ಕಾಗಿ ಕಾಯಿರಿ ಹಾಗೂ ಕೀಟನಾಶಕದ ಲೇಬಲ್‌ನಲ್ಲಿರುವ ಸೂಚನೆಗಳನ್ನು ಪಾಲಿಸಿ.",
    },
    "Weather is comparatively calmer, but check leaf wetness, wind at the field and the product label before spraying.": {
        "hi": "मौसम अपेक्षाकृत शांत है, लेकिन छिड़काव से पहले पत्तियों की नमी, खेत पर हवा और उत्पाद का लेबल जाँच लें।",
        "kn": "ಹವಾಮಾನ ಸಾಪೇಕ್ಷವಾಗಿ ಶಾಂತವಾಗಿದೆ, ಆದರೆ ಸಿಂಪಡಿಸುವ ಮೊದಲು ಎಲೆಗಳ ತೇವ, ಹೊಲದಲ್ಲಿನ ಗಾಳಿ ಮತ್ತು ಉತ್ಪನ್ನದ ಲೇಬಲ್ ಪರಿಶೀಲಿಸಿ.",
    },
    "Rain may affect drying and storage. Keep harvested produce covered and avoid field work on waterlogged soil.": {
        "hi": "बारिश से सुखाने और भंडारण पर असर पड़ सकता है। कटी हुई उपज को ढककर रखें और जलभराव वाली मिट्टी में खेत का काम न करें।",
        "kn": "ಮಳೆಯಿಂದ ಒಣಗಿಸುವುದು ಮತ್ತು ಸಂಗ್ರಹಣೆಗೆ ತೊಂದರೆಯಾಗಬಹುದು. ಕೊಯ್ಲು ಮಾಡಿದ ಬೆಳೆಯನ್ನು ಮುಚ್ಚಿಡಿ ಮತ್ತು ನೀರು ನಿಂತ ಮಣ್ಣಿನಲ್ಲಿ ಹೊಲದ ಕೆಲಸ ಮಾಡಬೇಡಿ.",
    },
    "A relatively drier period is forecast. Harvest only if the crop is mature and the field is trafficable.": {
        "hi": "अपेक्षाकृत सूखे मौसम का पूर्वानुमान है। फसल पकने पर और खेत में चलने लायक होने पर ही कटाई करें।",
        "kn": "ತುಲನಾತ್ಮಕವಾಗಿ ಒಣ ಹವಾಮಾನದ ಮುನ್ಸೂಚನೆ ಇದೆ. ಬೆಳೆ ಪಕ್ವವಾಗಿದ್ದರೆ ಮತ್ತು ಹೊಲದಲ್ಲಿ ಓಡಾಡಲು ಸಾಧ್ಯವಿದ್ದರೆ ಮಾತ್ರ ಕೊಯ್ಲು ಮಾಡಿ.",
    },
    "Heat stress is possible. Avoid midday field work and check crop moisture needs.": {
        "hi": "गर्मी का तनाव हो सकता है। दोपहर में खेत का काम न करें और फसल की नमी की ज़रूरत जाँचें।",
        "kn": "ಶಾಖದ ಒತ್ತಡ ಉಂಟಾಗಬಹುದು. ಮಧ್ಯಾಹ್ನ ಹೊಲದ ಕೆಲಸ ಮಾಡಬೇಡಿ ಮತ್ತು ಬೆಳೆಯ ತೇವಾಂಶದ ಅಗತ್ಯವನ್ನು ಪರಿಶೀಲಿಸಿ.",
    },
    "Cool conditions may affect sensitive crops. Follow local crop guidance.": {
        "hi": "ठंडा मौसम संवेदनशील फसलों को प्रभावित कर सकता है। स्थानीय फसल मार्गदर्शन का पालन करें।",
        "kn": "ತಂಪಾದ ಹವಾಮಾನವು ಸೂಕ್ಷ್ಮ ಬೆಳೆಗಳ ಮೇಲೆ ಪರಿಣಾಮ ಬೀರಬಹುದು. ಸ್ಥಳೀಯ ಬೆಳೆ ಮಾರ್ಗದರ್ಶನವನ್ನು ಪಾಲಿಸಿ.",
    },
    "No extreme temperature threshold is detected in the current reading.": {
        "hi": "वर्तमान रीडिंग में तापमान की कोई चरम सीमा नहीं मिली।",
        "kn": "ಪ್ರಸ್ತುತ ಅಳತೆಯಲ್ಲಿ ತೀವ್ರ ತಾಪಮಾನದ ಮಿತಿ ಕಂಡುಬಂದಿಲ್ಲ.",
    },
    # ---- crop plan ----
    "This month is within a commonly used sowing window for this crop in some Indian regions. Confirm the district recommendation before planting.": {
        "hi": "यह महीना भारत के कुछ क्षेत्रों में इस फसल की सामान्य बुवाई अवधि में आता है। बुवाई से पहले अपने जिले की सिफारिश की पुष्टि करें।",
        "kn": "ಈ ತಿಂಗಳು ಭಾರತದ ಕೆಲವು ಪ್ರದೇಶಗಳಲ್ಲಿ ಈ ಬೆಳೆಯ ಸಾಮಾನ್ಯ ಬಿತ್ತನೆ ಅವಧಿಯಲ್ಲಿ ಬರುತ್ತದೆ. ಬಿತ್ತನೆ ಮಾಡುವ ಮೊದಲು ನಿಮ್ಮ ಜಿಲ್ಲೆಯ ಶಿಫಾರಸನ್ನು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
    },
    "This month is outside the main sowing months listed in this broad India-level calendar. Check whether a local irrigated or alternate-season crop is recommended.": {
        "hi": "यह महीना इस सामान्य भारत-स्तरीय कैलेंडर में दी गई मुख्य बुवाई अवधि के बाहर है। देखें कि क्या स्थानीय सिंचित या वैकल्पिक मौसम की फसल की सिफारिश है।",
        "kn": "ಈ ತಿಂಗಳು ಈ ಸಾಮಾನ್ಯ ಭಾರತ ಮಟ್ಟದ ಕ್ಯಾಲೆಂಡರ್‌ನಲ್ಲಿ ಪಟ್ಟಿ ಮಾಡಿರುವ ಮುಖ್ಯ ಬಿತ್ತನೆ ತಿಂಗಳುಗಳ ಹೊರಗಿದೆ. ಸ್ಥಳೀಯವಾಗಿ ನೀರಾವರಿ ಅಥವಾ ಬೇರೆ ಋತುವಿನ ಬೆಳೆಯನ್ನು ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆಯೇ ಎಂದು ಪರಿಶೀಲಿಸಿ.",
    },
    "Select a crop to view its usual sowing season.": {
        "hi": "सामान्य बुवाई का मौसम देखने के लिए फसल चुनें।",
        "kn": "ಸಾಮಾನ್ಯ ಬಿತ್ತನೆ ಋತುವನ್ನು ನೋಡಲು ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    },
    "Select a crop to view its usual harvest period.": {
        "hi": "सामान्य कटाई अवधि देखने के लिए फसल चुनें।",
        "kn": "ಸಾಮಾನ್ಯ ಕೊಯ್ಲು ಅವಧಿಯನ್ನು ನೋಡಲು ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    },
    "Choose a crop from the list to see its crop calendar.": {
        "hi": "फसल कैलेंडर देखने के लिए सूची से फसल चुनें।",
        "kn": "ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್ ನೋಡಲು ಪಟ್ಟಿಯಿಂದ ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    },
    "Crop calendars vary by district, variety, soil, irrigation and local agricultural guidance.": {
        "hi": "फसल कैलेंडर जिले, किस्म, मिट्टी, सिंचाई और स्थानीय कृषि मार्गदर्शन के अनुसार बदलते हैं।",
        "kn": "ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್‌ಗಳು ಜಿಲ್ಲೆ, ತಳಿ, ಮಣ್ಣು, ನೀರಾವರಿ ಮತ್ತು ಸ್ಥಳೀಯ ಕೃಷಿ ಮಾರ್ಗದರ್ಶನದ ಪ್ರಕಾರ ಬದಲಾಗುತ್ತವೆ.",
    },
    "Not selected": {"hi": "चयनित नहीं", "kn": "ಆಯ್ಕೆ ಮಾಡಿಲ್ಲ"},
    # ---- crop names ----
    "Rice / Paddy": {"hi": "चावल / धान", "kn": "ಭತ್ತ / ಅಕ್ಕಿ"},
    "Maize": {"hi": "मक्का", "kn": "ಮೆಕ್ಕೆಜೋಳ"},
    "Ragi / Finger millet": {"hi": "रागी / मंडुआ", "kn": "ರಾಗಿ"},
    "Sugarcane": {"hi": "गन्ना", "kn": "ಕಬ್ಬು"},
    "Cotton": {"hi": "कपास", "kn": "ಹತ್ತಿ"},
    "Groundnut": {"hi": "मूंगफली", "kn": "ಕಡಲೆಕಾಯಿ (ನೆಲಗಡಲೆ)"},
    "Tomato": {"hi": "टमाटर", "kn": "ಟೊಮೇಟೊ"},
    "Pearl millet / Millet": {"hi": "बाजरा / मोटा अनाज", "kn": "ಸಜ್ಜೆ / ಸಿರಿಧಾನ್ಯ"},
    "Wheat": {"hi": "गेहूं", "kn": "ಗೋಧಿ"},
    "Soybean": {"hi": "सोयाबीन", "kn": "ಸೋಯಾಬೀನ್"},
    "Potato": {"hi": "आलू", "kn": "ಆಲೂಗಡ್ಡೆ"},
    "Chickpea / Gram": {"hi": "चना", "kn": "ಕಡಲೆ"},
    "Onion": {"hi": "प्याज", "kn": "ಈರುಳ್ಳಿ"},
    "Turmeric": {"hi": "हल्दी", "kn": "ಅರಿಶಿನ"},
    # ---- notes / source ----
    "These are weather-suitable days only, not a confirmation that the crop is in its correct biological stage.": {
        "hi": "ये केवल मौसम के अनुसार उपयुक्त दिन हैं; यह पुष्टि नहीं कि फसल सही जैविक अवस्था में है।",
        "kn": "ಇವು ಹವಾಮಾನದ ದೃಷ್ಟಿಯಿಂದ ಸೂಕ್ತ ದಿನಗಳು ಮಾತ್ರ; ಬೆಳೆ ಸರಿಯಾದ ಜೈವಿಕ ಹಂತದಲ್ಲಿದೆ ಎಂಬುದರ ದೃಢೀಕರಣವಲ್ಲ.",
    },
    "Crop suitability and sowing dates depend on district, soil type, variety and irrigation access. Use the crop calendar as general guidance and confirm with the local KVK / agriculture department.": {
        "hi": "फसल की उपयुक्तता और बुवाई की तारीखें जिले, मिट्टी के प्रकार, किस्म और सिंचाई की उपलब्धता पर निर्भर करती हैं। फसल कैलेंडर को सामान्य मार्गदर्शन मानें और स्थानीय केवीके / कृषि विभाग से पुष्टि करें।",
        "kn": "ಬೆಳೆಯ ಸೂಕ್ತತೆ ಮತ್ತು ಬಿತ್ತನೆ ದಿನಾಂಕಗಳು ಜಿಲ್ಲೆ, ಮಣ್ಣಿನ ಪ್ರಕಾರ, ತಳಿ ಮತ್ತು ನೀರಾವರಿ ಲಭ್ಯತೆಯನ್ನು ಅವಲಂಬಿಸಿರುತ್ತವೆ. ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್ ಅನ್ನು ಸಾಮಾನ್ಯ ಮಾರ್ಗದರ್ಶನವಾಗಿ ಬಳಸಿ ಮತ್ತು ಸ್ಥಳೀಯ ಕೆವಿಕೆ / ಕೃಷಿ ಇಲಾಖೆಯೊಂದಿಗೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
    },
    "Weather forecast from WeatherGPT weather service plus broad India crop-season reference rules. Not an official district KVK / agriculture department calendar.": {
        "hi": "वेदरजीपीटी मौसम सेवा का पूर्वानुमान तथा भारत-स्तरीय फसल-मौसम संदर्भ नियम। यह जिले के केवीके / कृषि विभाग का आधिकारिक कैलेंडर नहीं है।",
        "kn": "ವೆದರ್‌ಜಿಪಿಟಿ ಹವಾಮಾನ ಸೇವೆಯ ಮುನ್ಸೂಚನೆ ಮತ್ತು ಭಾರತ ಮಟ್ಟದ ಬೆಳೆ-ಋತು ಉಲ್ಲೇಖ ನಿಯಮಗಳು. ಇದು ಜಿಲ್ಲೆಯ ಕೆವಿಕೆ / ಕೃಷಿ ಇಲಾಖೆಯ ಅಧಿಕೃತ ಕ್ಯಾಲೆಂಡರ್ ಅಲ್ಲ.",
    },
    # ---- UI labels ----
    "Crop calendar": {"hi": "फसल कैलेंडर", "kn": "ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್"},
    "Best sowing period": {"hi": "बुवाई की उपयुक्त अवधि", "kn": "ಬಿತ್ತನೆಗೆ ಸೂಕ್ತ ಅವಧಿ"},
    "Usual harvest period": {"hi": "सामान्य कटाई अवधि", "kn": "ಸಾಮಾನ್ಯ ಕೊಯ್ಲು ಅವಧಿ"},
    "Typical crop duration": {"hi": "फसल की सामान्य अवधि", "kn": "ಬೆಳೆಯ ಸಾಮಾನ್ಯ ಅವಧಿ"},
    "Current season": {"hi": "वर्तमान मौसम", "kn": "ಪ್ರಸ್ತುತ ಋತು"},
    "Weather-suitable days in the next 10 days": {"hi": "अगले 10 दिनों में मौसम के अनुसार उपयुक्त दिन", "kn": "ಮುಂದಿನ 10 ದಿನಗಳಲ್ಲಿ ಹವಾಮಾನಕ್ಕೆ ಸೂಕ್ತವಾದ ದಿನಗಳು"},
    "Sowing / transplanting": {"hi": "बुवाई / रोपाई", "kn": "ಬಿತ್ತನೆ / ನಾಟಿ"},
    "Harvesting / drying": {"hi": "कटाई / सुखाना", "kn": "ಕೊಯ್ಲು / ಒಣಗಿಸುವುದು"},
    "Calmer spraying window": {"hi": "छिड़काव के लिए शांत मौसम", "kn": "ಸಿಂಪಡಣೆಗೆ ಶಾಂತ ಹವಾಮಾನದ ಅವಧಿ"},
    "Farming weather advisory": {"hi": "खेती मौसम सलाह", "kn": "ಕೃಷಿ ಹವಾಮಾನ ಸಲಹೆ"},
    "Choose a crop to see its usual sowing and harvest seasons, plus weather-suitable workdays for the next 10 days. Calendar dates are broad regional guidance, not a district-specific official recommendation.": {
        "hi": "फसल चुनें और उसकी सामान्य बुवाई व कटाई का मौसम तथा अगले 10 दिनों के मौसम के अनुसार उपयुक्त कार्य-दिवस देखें। कैलेंडर की तिथियाँ व्यापक क्षेत्रीय मार्गदर्शन हैं, जिले की आधिकारिक सिफारिश नहीं।",
        "kn": "ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ ಮತ್ತು ಅದರ ಸಾಮಾನ್ಯ ಬಿತ್ತನೆ ಹಾಗೂ ಕೊಯ್ಲು ಋತುಗಳನ್ನು ಮತ್ತು ಮುಂದಿನ 10 ದಿನಗಳ ಹವಾಮಾನಕ್ಕೆ ಸೂಕ್ತವಾದ ಕೆಲಸದ ದಿನಗಳನ್ನು ನೋಡಿ. ಕ್ಯಾಲೆಂಡರ್ ದಿನಾಂಕಗಳು ವಿಶಾಲ ಪ್ರಾದೇಶಿಕ ಮಾರ್ಗದರ್ಶನವಾಗಿದ್ದು, ಜಿಲ್ಲೆಗೆ ನಿರ್ದಿಷ್ಟವಾದ ಅಧಿಕೃತ ಶಿಫಾರಸಲ್ಲ.",
    },
    "Select a crop": {"hi": "फसल चुनें", "kn": "ಬೆಳೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ"},
    "Get crop calendar & advisory": {"hi": "फसल कैलेंडर और सलाह पाएँ", "kn": "ಬೆಳೆ ಕ್ಯಾಲೆಂಡರ್ ಮತ್ತು ಸಲಹೆ ಪಡೆಯಿರಿ"},
    "Loading…": {"hi": "लोड हो रहा है…", "kn": "ಲೋಡ್ ಆಗುತ್ತಿದೆ…"},
    "Temperature": {"hi": "तापमान", "kn": "ತಾಪಮಾನ"},
    "Rain probability": {"hi": "बारिश की संभावना", "kn": "ಮಳೆಯ ಸಾಧ್ಯತೆ"},
    "Rainfall now": {"hi": "अभी की वर्षा", "kn": "ಈಗಿನ ಮಳೆ"},
    "Wind speed": {"hi": "हवा की गति", "kn": "ಗಾಳಿಯ ವೇಗ"},
    "No suitable dry window identified": {"hi": "कोई उपयुक्त सूखा समय नहीं मिला", "kn": "ಯಾವುದೇ ಸೂಕ್ತ ಒಣ ಅವಧಿ ಕಂಡುಬಂದಿಲ್ಲ"},
    "No suitable calm window identified": {"hi": "कोई उपयुक्त शांत समय नहीं मिला", "kn": "ಯಾವುದೇ ಸೂಕ್ತ ಶಾಂತ ಅವಧಿ ಕಂಡುಬಂದಿಲ್ಲ"},
}

PARTIAL_NOTICE = {
    "en": "Some text could not be translated and is shown in English.",
    "hi": "कुछ पाठ का अनुवाद नहीं हो सका और अंग्रेज़ी में दिखाया गया है।",
    "kn": "ಕೆಲವು ಪಠ್ಯವನ್ನು ಅನುವಾದಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ; ಅದನ್ನು ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ತೋರಿಸಲಾಗಿದೆ.",
}


def offline_lookup(text: str, lang: str) -> str | None:
    return OFFLINE.get(text, {}).get((lang or "").split("-")[0].lower())
