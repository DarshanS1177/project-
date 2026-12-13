"""Offline Hindi and Kannada text for WeatherGPT's fixed local-alert templates."""

from __future__ import annotations

import re


def _number(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def translate_local_alert(headline: str, detail: str, language: str, location: str) -> tuple[str, str] | None:
    """Translate the alert types produced by the local forecast-threshold endpoint."""
    language = (language or "").split("-")[0].lower()
    if language not in {"hi", "kn"}:
        return None

    if language == "hi":
        headings = {
            "Rainfall watch": "बारिश की संभावना पर नज़र रखें",
            "Strong wind watch": "तेज़ हवा की चेतावनी",
            "High temperature watch": "ज़्यादा तापमान की चेतावनी",
            "Routine weather conditions": "मौसम सामान्य है",
        }
        if headline == "Rainfall watch":
            rain = _number(r"Rain probability is ([\d.]+)%", detail) or "—"
            amount = _number(r"with ([\d.]+) mm", detail) or "—"
            text = f"बारिश की संभावना {rain}% है। अभी {amount} मिमी बारिश दर्ज हुई है।"
        elif headline == "Strong wind watch":
            wind = _number(r"Wind speed is ([\d.]+) km/h", detail) or "—"
            text = f"हवा की गति {wind} किमी/घंटा है। बाहर की हल्की चीज़ें सुरक्षित रखें और स्थानीय मौसम जानकारी देखें।"
        elif headline == "High temperature watch":
            temp = _number(r"Temperature is ([\d.]+)°C", detail) or "—"
            text = f"तापमान {temp}°C है। दोपहर में देर तक धूप में न रहें और पानी पीते रहें।"
        else:
            text = f"{location} के मौजूदा मौसम आँकड़ों में तेज़ मौसम का संकेत नहीं मिला। नया पूर्वानुमान देखते रहें।"
        return headings[headline], text

    headings = {
        "Rainfall watch": "ಮಳೆಯ ಸಾಧ್ಯತೆ ಗಮನಿಸಿ",
        "Strong wind watch": "ಬಲವಾದ ಗಾಳಿಯ ಎಚ್ಚರಿಕೆ",
        "High temperature watch": "ಹೆಚ್ಚಿನ ತಾಪಮಾನದ ಎಚ್ಚರಿಕೆ",
        "Routine weather conditions": "ಹವಾಮಾನ ಸಾಮಾನ್ಯವಾಗಿದೆ",
    }
    if headline == "Rainfall watch":
        rain = _number(r"Rain probability is ([\d.]+)%", detail) or "—"
        amount = _number(r"with ([\d.]+) mm", detail) or "—"
        text = f"ಮಳೆಯ ಸಾಧ್ಯತೆ {rain}%. ಈಗ {amount} ಮಿಮೀ ಮಳೆ ದಾಖಲಾಗಿದೆ."
    elif headline == "Strong wind watch":
        wind = _number(r"Wind speed is ([\d.]+) km/h", detail) or "—"
        text = f"ಗಾಳಿಯ ವೇಗ {wind} ಕಿಮೀ/ಗಂ. ಹೊರಗಿನ ಸಡಿಲ ವಸ್ತುಗಳನ್ನು ಭದ್ರಪಡಿಸಿ ಮತ್ತು ಸ್ಥಳೀಯ ಹವಾಮಾನ ಮಾಹಿತಿ ಪರಿಶೀಲಿಸಿ."
    elif headline == "High temperature watch":
        temp = _number(r"Temperature is ([\d.]+)°C", detail) or "—"
        text = f"ತಾಪಮಾನ {temp}°C ಇದೆ. ಮಧ್ಯಾಹ್ನ ಹೆಚ್ಚು ಹೊತ್ತು ಬಿಸಿಲಿನಲ್ಲಿ ಇರಬೇಡಿ ಮತ್ತು ನೀರು ಕುಡಿಯಿರಿ."
    else:
        text = f"{location} ದ ಪ್ರಸ್ತುತ ಹವಾಮಾನದಲ್ಲಿ ತೀವ್ರ ಸ್ಥಿತಿಯ ಸೂಚನೆ ಕಂಡುಬಂದಿಲ್ಲ. ಹೊಸ ಮುನ್ಸೂಚನೆ ಪರಿಶೀಲಿಸುತ್ತಿರಿ."
    return headings[headline], text


def local_alert_notice(language: str) -> str | None:
    language = (language or "").split("-")[0].lower()
    return {
        "hi": "ये संकेत मौसम पूर्वानुमान पर आधारित हैं; ये आधिकारिक चेतावनी या समाचार नहीं हैं। स्थानीय आधिकारिक सूचना देखें।",
        "kn": "ಈ ಸೂಚನೆಗಳು ಹವಾಮಾನ ಮುನ್ಸೂಚನೆಯ ಆಧಾರಿತವಾಗಿವೆ; ಇವು ಅಧಿಕೃತ ಎಚ್ಚರಿಕೆ ಅಥವಾ ಸುದ್ದಿಯಲ್ಲ. ಸ್ಥಳೀಯ ಅಧಿಕೃತ ಮಾಹಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಿ.",
    }.get(language)


def local_severity_label(severity: str, language: str) -> str:
    code = (language or "").split("-")[0].lower()
    labels = {
        "hi": {"low": "कम", "moderate": "मध्यम", "high": "ज़्यादा"},
        "kn": {"low": "ಕಡಿಮೆ", "moderate": "ಮಧ್ಯಮ", "high": "ಹೆಚ್ಚು"},
    }
    return labels.get(code, {}).get(severity, severity)
