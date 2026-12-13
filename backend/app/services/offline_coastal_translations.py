"""Keyless Kannada and Hindi translations for coastal alert summaries."""

from __future__ import annotations

import re


_ALERT_LABELS = {
    "kn": {
        "squally_weather": "ಬಿರುಗಾಳಿ ಮತ್ತು ಭಾರಿ ಮಳೆಯ ಎಚ್ಚರಿಕೆ",
        "high_wave": "ಎತ್ತರದ ಅಲೆಗಳ ಎಚ್ಚರಿಕೆ",
        "fisherman_warning": "ಮೀನುಗಾರರ ಸುರಕ್ಷತಾ ಎಚ್ಚರಿಕೆ",
        "cyclone_watch": "ಚಂಡಮಾರುತದ ನಿಗಾ ಎಚ್ಚರಿಕೆ",
        "coastal_advisory": "ಕರಾವಳಿ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆ",
    },
    "hi": {
        "squally_weather": "तेज़ हवा और भारी बारिश की चेतावनी",
        "high_wave": "ऊँची लहरों की चेतावनी",
        "fisherman_warning": "मछुआरों की सुरक्षा चेतावनी",
        "cyclone_watch": "चक्रवात पर नज़र रखने की चेतावनी",
        "coastal_advisory": "तटीय मौसम की चेतावनी",
    },
}

_SEVERITY = {
    "kn": {"Yellow": "ಹಳದಿ", "Orange": "ಕಿತ್ತಳೆ", "Red": "ಕೆಂಪು", "Green": "ಹಸಿರು"},
    "hi": {"Yellow": "पीली", "Orange": "नारंगी", "Red": "लाल", "Green": "हरी"},
}


def _point_name(name: str, language: str) -> str:
    name = re.sub(r"\s+Coast$", "", name, flags=re.IGNORECASE)
    suffix = "ಕರಾವಳಿ" if language == "kn" else "तट"
    return f"{name} {suffix}" if name else suffix


def translate_coastal_alert(alert, language: str) -> tuple[str, str, str] | None:
    """Return a concise offline summary while preserving the source measurements."""
    code = (language or "").split("-")[0].lower()
    labels = _ALERT_LABELS.get(code)
    if not labels:
        return None

    label = labels.get(alert.alert_type, "ಕರಾವಳಿ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆ" if code == "kn" else "तटीय मौसम की चेतावनी")
    severity = _SEVERITY[code].get(alert.severity, "")
    place = _point_name(alert.point_name, code)
    headline = f"{place}: {severity} {label}" if severity else f"{place}: {label}"

    parts = []
    if alert.wave_height_m is not None:
        wave = f"{alert.wave_height_m:g}"
        parts.append(
            f"ಅಲೆಗಳು ಸುಮಾರು {wave} ಮೀಟರ್ ಎತ್ತರ ಇರಬಹುದು" if code == "kn"
            else f"लहरें लगभग {wave} मीटर ऊँची हो सकती हैं"
        )
    if alert.wind_gust_kmh is not None:
        wind = f"{alert.wind_gust_kmh:g}"
        parts.append(
            f"ಗಾಳಿಯ ವೇಗ ಗಂಟೆಗೆ {wind} ಕಿ.ಮೀ. ತಲುಪಬಹುದು" if code == "kn"
            else f"हवा की रफ़्तार {wind} किमी/घंटा तक पहुँच सकती है"
        )
    if parts:
        description = ("ಈ ಕರಾವಳಿ ಭಾಗದಲ್ಲಿ " if code == "kn" else "इस तटीय इलाके में ") + "। ".join(parts) + "।"
    else:
        description = (
            "ಸಮುದ್ರದ ಸ್ಥಿತಿಯಲ್ಲಿ ಎಚ್ಚರಿಕೆ ಇರಬಹುದು. ಹೊರಡುವ ಮೊದಲು ಸ್ಥಳೀಯ ಅಧಿಕೃತ ಸೂಚನೆ ನೋಡಿ."
            if code == "kn" else "समुद्र की स्थिति बदल सकती है। निकलने से पहले स्थानीय आधिकारिक सूचना देखें।"
        )

    source_advisory = alert.fishermen_advisory or ""
    no_go = re.search(r"not to venture|NOT to venture|suspension|stay ashore", source_advisory, re.IGNORECASE)
    hours = re.search(r"(\d+)\s*hours?", source_advisory, re.IGNORECASE)
    if no_go:
        if hours:
            duration = hours.group(1)
            advisory = (
                f"ಮೀನುಗಾರರು ಮುಂದಿನ {duration} ಗಂಟೆಗಳ ಕಾಲ ಸಮುದ್ರಕ್ಕೆ ಹೋಗಬೇಡಿ."
                if code == "kn" else f"मछुआरे अगले {duration} घंटे समुद्र में न जाएँ।"
            )
        else:
            advisory = (
                "ಅಧಿಕೃತ ಸೂಚನೆ ಬರುವವರೆಗೆ ಮೀನುಗಾರರು ಸಮುದ್ರಕ್ಕೆ ಹೋಗಬೇಡಿ."
                if code == "kn" else "आधिकारिक सूचना मिलने तक मछुआरे समुद्र में न जाएँ।"
            )
    elif re.search(r"caution|avoid|monitor|follow|secure", source_advisory, re.IGNORECASE):
        advisory = (
            "ಸಮುದ್ರಕ್ಕೆ ತೆರಳುವ ಮೊದಲು ಬಂದರು ಮತ್ತು ಸ್ಥಳೀಯ ಅಧಿಕಾರಿಗಳ ಸೂಚನೆ ಪಾಲಿಸಿ."
            if code == "kn" else "समुद्र में जाने से पहले बंदरगाह और स्थानीय अधिकारियों की सूचना मानें।"
        )
    else:
        advisory = (
            "ಜೀವ ರಕ್ಷಕ ಜಾಕೆಟ್ ಧರಿಸಿ ಮತ್ತು ಸ್ಥಳೀಯ ಅಧಿಕೃತ ಸೂಚನೆಗಳನ್ನು ಪಾಲಿಸಿ."
            if code == "kn" else "लाइफ जैकेट पहनें और स्थानीय आधिकारिक सूचनाओं का पालन करें।"
        )

    return headline, description, advisory
