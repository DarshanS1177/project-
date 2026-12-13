"""Small offline chat fallbacks for Hindi and Kannada."""

from __future__ import annotations

from app.schemas import CoastalAlertResponse, NormalizedWeatherBundle, RoleType


def render_offline_chat(language: str, role: RoleType, weather: NormalizedWeatherBundle) -> str | None:
    """Return a short grounded answer when the free translation service is unavailable."""
    language = (language or "en").split("-")[0].lower()
    condition = {
        "Clear sky": ("आसमान साफ़ है", "ಆಕಾಶ ಸ್ವಚ್ಛವಾಗಿದೆ"),
        "Mainly clear": ("आसमान ज़्यादातर साफ़ है", "ಆಕಾಶ ಬಹುತೇಕ ಸ್ವಚ್ಛವಾಗಿದೆ"),
        "Partly cloudy": ("आसमान में कुछ बादल हैं", "ಆಕಾಶದಲ್ಲಿ ಕೆಲ ಮೋಡಗಳಿವೆ"),
        "Overcast": ("आसमान में बादल छाए हैं", "ಆಕಾಶ ಮೋಡದಿಂದ ಮುಚ್ಚಿದೆ"),
        "Rain": ("बारिश हो रही है", "ಮಳೆಯಾಗುತ್ತಿದೆ"),
        "Light rain": ("हल्की बारिश हो रही है", "ಹಗುರ ಮಳೆಯಾಗುತ್ತಿದೆ"),
        "Thunderstorm": ("गरज के साथ बारिश हो सकती है", "ಗುಡುಗು ಸಹಿತ ಮಳೆಯಾಗಬಹುದು"),
        "Fog": ("धुंध है", "ಮಂಜು ಇದೆ"),
    }.get(weather.condition, ("मौसम " + weather.condition + " है", "ಹವಾಮಾನ " + weather.condition + " ಇದೆ"))
    role_advice = {
        "farmer": ("बारिश या तेज़ हवा हो तो छिड़काव रोकें।", "ಮಳೆ ಅಥವಾ ಬಲವಾದ ಗಾಳಿ ಇದ್ದರೆ ಸಿಂಪಡಣೆ ಮಾಡಬೇಡಿ."),
        "fisherman": ("समुद्र में जाने से पहले आधिकारिक चेतावनी देखें।", "ಸಮುದ್ರಕ್ಕೆ ಹೋಗುವ ಮೊದಲು ಅಧಿಕೃತ ಎಚ್ಚರಿಕೆ ಪರಿಶೀಲಿಸಿ."),
        "coast_guard": ("स्थानीय मौसम और आधिकारिक समुद्री चेतावनी देखें।", "ಸ್ಥಳೀಯ ಹವಾಮಾನ ಮತ್ತು ಅಧಿಕೃತ ಸಮುದ್ರ ಎಚ್ಚರಿಕೆ ಪರಿಶೀಲಿಸಿ."),
        "commuter": ("बारिश की संभावना हो तो छाता रखें।", "ಮಳೆಯ ಸಾಧ್ಯತೆ ಇದ್ದರೆ ಛತ್ರಿ ತೆಗೆದುಕೊಂಡು ಹೋಗಿ."),
        "student": ("बाहर की योजना मौसम देखकर बनाएं।", "ಹೊರಗಿನ ಯೋಜನೆಗಳನ್ನು ಹವಾಮಾನ ನೋಡಿ ಮಾಡಿ."),
        "general": ("बाहर जाने से पहले मौसम और चेतावनी देखें।", "ಹೊರಗೆ ಹೋಗುವ ಮೊದಲು ಹವಾಮಾನ ಮತ್ತು ಎಚ್ಚರಿಕೆ ಪರಿಶೀಲಿಸಿ."),
    }.get(role, ("बाहर जाने से पहले मौसम देखें।", "ಹೊರಗೆ ಹೋಗುವ ಮೊದಲು ಹವಾಮಾನ ಪರಿಶೀಲಿಸಿ."))
    name = weather.location_name
    if language == "hi":
        return f"{name} में {condition[0]}। तापमान {weather.temp_c}°C है और बारिश की संभावना {weather.rain_probability_pct}% है। {role_advice[0]}"
    if language == "kn":
        return f"{name} ನಲ್ಲಿ {condition[1]}. ತಾಪಮಾನ {weather.temp_c}°C ಮತ್ತು ಮಳೆಯ ಸಾಧ್ಯತೆ {weather.rain_probability_pct}%. {role_advice[1]}"
    return None
