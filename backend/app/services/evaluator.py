"""50-Question End-to-End Evaluation Suite for WeatherGPT."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import EvaluationRun
from app.schemas import EvaluateResponse, RoleType
from app.services.orchestrator import run_chat_pipeline

# 50 diverse questions spanning EN/HI/KN/TA, all 5 roles, inland cities, and all 13 coastal states/UTs
EVAL_QUESTIONS: list[dict[str, Any]] = [
    # --- Inland Farmer / Agricultural (1-10) ---
    {"id": 1, "query": "Can I spray pesticides on my crops in Bengaluru today?", "location": "Bengaluru", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False, "expected_state": "Karnataka"},
    {"id": 2, "query": "Is it good for crop spraying in Mysuru tomorrow?", "location": "Mysuru", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False, "expected_state": "Karnataka"},
    {"id": 3, "query": "Irrigation advice for farmers in Pune today", "location": "Pune", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False, "expected_state": "Maharashtra"},
    {"id": 4, "query": "Should farmers harvest paddy in Hyderabad this week?", "location": "Hyderabad", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False, "expected_state": "Maharashtra"},
    {"id": 5, "query": "क्या आज जयपुर में फसल पर छिड़काव करना सुरक्षित है?", "location": "Jaipur", "expected_role": "farmer", "expected_lang": "hi", "expected_coastal": False},
    {"id": 6, "query": "ಮಂಡ್ಯದಲ್ಲಿ ಇಂದು ರೈತರು ಕೀಟನಾಶಕ ಸಿಂಪಡಿಸಬಹುದೇ?", "location": "Mandya", "expected_role": "farmer", "expected_lang": "kn", "expected_coastal": False},
    {"id": 7, "query": "10-day forecast for farming in Nashik", "location": "Nashik", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False},
    {"id": 8, "query": "Can I irrigate wheat fields in Lucknow today?", "location": "Lucknow", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False},
    {"id": 9, "query": "Farmer rain advisory for Nagpur", "location": "Nagpur", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": False},
    {"id": 10, "query": "बेंगलुरु में किसान के लिए आज का मौसम और सलाह क्या है?", "location": "Bengaluru", "expected_role": "farmer", "expected_lang": "hi", "expected_coastal": False},

    # --- Commuter & Student / AQI & Urban (11-20) ---
    {"id": 11, "query": "Should I carry a raincoat for my office commute in Bengaluru?", "location": "Bengaluru", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": False},
    {"id": 12, "query": "How is the AQI and traffic weather for a commuter in Delhi today?", "location": "Delhi", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": False},
    {"id": 13, "query": "Is it safe for school students to play outdoor sports in Delhi today?", "location": "Delhi", "expected_role": "student", "expected_lang": "en", "expected_coastal": False},
    {"id": 14, "query": "College commute weather in Pune today", "location": "Pune", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": False},
    {"id": 15, "query": "दिल्ली में आज छात्र के लिए AQI और मौसम कैसा है?", "location": "Delhi", "expected_role": "student", "expected_lang": "hi", "expected_coastal": False},
    {"id": 16, "query": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಕಚೇರಿ ಪ್ರಯಾಣಕ್ಕೆ ಛತ್ರಿ ಬೇಕೇ?", "location": "Bengaluru", "expected_role": "commuter", "expected_lang": "kn", "expected_coastal": False},
    {"id": 17, "query": "Student campus weather forecast in Jaipur", "location": "Jaipur", "expected_role": "student", "expected_lang": "en", "expected_coastal": False},
    {"id": 18, "query": "Commuter driving rain check in Hyderabad", "location": "Hyderabad", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": False},
    {"id": 19, "query": "General weather summary in Ahmedabad today", "location": "Ahmedabad", "expected_role": "general", "expected_lang": "en", "expected_coastal": False},
    {"id": 20, "query": "10-day weather outlook in Bhopal", "location": "Bhopal", "expected_role": "general", "expected_lang": "en", "expected_coastal": False},

    # --- Coastal States (9 States) Fisherman & Coastal Alerts (21-38) ---
    {"id": 21, "query": "Is it safe for fishermen to go to sea near Veraval, Gujarat?", "location": "Veraval", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Gujarat"},
    {"id": 22, "query": "High wave and tide conditions near Kandla port in Kutch", "location": "Kandla", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Gujarat"},
    {"id": 23, "query": "Coastal weather and wave alert for Mumbai commuter", "location": "Mumbai", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Maharashtra"},
    {"id": 24, "query": "Fishing boat advisory for Ratnagiri coast", "location": "Ratnagiri", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Maharashtra"},
    {"id": 25, "query": "Sea conditions near Panaji, North Goa for fishermen", "location": "Panaji", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Goa"},
    {"id": 26, "query": "ಮಂಗಳೂರು ಮೀನುಗಾರರಿಗೆ ಇಂದು ಸಮುದ್ರ ಎಚ್ಚರಿಕೆ ಇದೆಯೇ?", "location": "Mangaluru", "expected_role": "fisherman", "expected_lang": "kn", "expected_coastal": True, "expected_coastal_state": "Karnataka"},
    {"id": 27, "query": "Wave height and boat safety in Udupi Malpe", "location": "Udupi", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Karnataka"},
    {"id": 28, "query": "Marine warning for fishermen near Kochi, Kerala", "location": "Kochi", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Kerala"},
    {"id": 29, "query": "Coastal weather in Kozhikode today", "location": "Kozhikode", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Kerala"},
    {"id": 30, "query": "Squally weather and rain alert in Chennai", "location": "Chennai", "expected_role": "general", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Tamil Nadu"},
    {"id": 31, "query": "Is sea safe for fishing boats at Rameshwaram Palk Bay?", "location": "Rameshwaram", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Tamil Nadu"},
    {"id": 32, "query": "Cyclone watch and marine advisory in Visakhapatnam", "location": "Visakhapatnam", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Andhra Pradesh"},
    {"id": 33, "query": "Coastal rain and farmer drainage advice in Kakinada", "location": "Kakinada", "expected_role": "farmer", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Andhra Pradesh"},
    {"id": 34, "query": "High wave and cyclone watch at Paradip, Odisha", "location": "Paradip", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Odisha"},
    {"id": 35, "query": "Weather for commuters in Puri today", "location": "Puri", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Odisha"},
    {"id": 36, "query": "Fisherman weather alert near Sagar Island Sundarbans", "location": "Sagar Island", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "West Bengal"},
    {"id": 37, "query": "Weather and coastal alert at Digha beach", "location": "Digha", "expected_role": "general", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "West Bengal"},
    {"id": 38, "query": "चेन्नई में मछुआरों के लिए समुद्र चेतावनी क्या है?", "location": "Chennai", "expected_role": "fisherman", "expected_lang": "hi", "expected_coastal": True, "expected_coastal_state": "Tamil Nadu"},

    # --- Coastal Union Territories (4 UTs) & Extra Cross-Checks (39-50) ---
    {"id": 39, "query": "Squally weather warning for Puducherry coast", "location": "Puducherry", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Puducherry"},
    {"id": 40, "query": "Marine forecast near Karaikal harbour", "location": "Karaikal", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Puducherry"},
    {"id": 41, "query": "Sea conditions for fishermen at Port Blair, Andaman", "location": "Port Blair", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Andaman and Nicobar Islands"},
    {"id": 42, "query": "Weather update for Nicobar islands", "location": "Nicobar", "expected_role": "general", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Andaman and Nicobar Islands"},
    {"id": 43, "query": "High wave advisory near Kavaratti, Lakshadweep", "location": "Kavaratti", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Lakshadweep"},
    {"id": 44, "query": "Coastal weather at Minicoy island", "location": "Minicoy", "expected_role": "general", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Lakshadweep"},
    {"id": 45, "query": "Coastal wind check near Daman for commuters", "location": "Daman", "expected_role": "commuter", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Dadra and Nagar Haveli and Daman and Diu"},
    {"id": 46, "query": "Fishing safety near Diu coast today", "location": "Diu", "expected_role": "fisherman", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Dadra and Nagar Haveli and Daman and Diu"},
    {"id": 47, "query": "How far is the nearest coast from Bengaluru and are there alerts?", "location": "Bengaluru", "expected_role": "general", "expected_lang": "en", "expected_coastal": False},
    {"id": 48, "query": "Nearest coastal alert check for Coimbatore", "location": "Coimbatore", "expected_role": "general", "expected_lang": "en", "expected_coastal": False},
    {"id": 49, "query": "Coastal coordinates weather test at Karwar", "lat": 14.8136, "lon": 74.1297, "location": "Karwar", "expected_role": "general", "expected_lang": "en", "expected_coastal": True, "expected_coastal_state": "Karnataka"},
    {"id": 50, "query": "ಹೈದರಾಬಾದ್ ನಗರದಲ್ಲಿ ಇಂದಿನ ಹವಾಮಾನ ಮತ್ತು ಪ್ರಯಾಣದ ಸಲಹೆ ನೀಡಿ", "location": "Hyderabad", "expected_role": "commuter", "expected_lang": "kn", "expected_coastal": False},
]


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


async def run_50_question_evaluation(
    db: Session,
    max_questions: int = 50,
    save_reports: bool = True,
    reports_dir: Optional[Path] = None,
) -> EvaluateResponse:
    """Execute the 50-question evaluation suite and write JSON & Markdown reports."""
    questions = EVAL_QUESTIONS[:max_questions]
    results: list[dict[str, Any]] = []

    grounded_pass = 0
    hallucinations_count = 0
    coastal_checks_total = 0
    coastal_checks_pass = 0
    latencies: list[float] = []
    languages_seen: set[str] = set()
    coastal_states_seen: set[str] = set()
    modes_seen: dict[str, int] = {}

    for q in questions:
        role_hint: Optional[RoleType] = None
        chat_resp, _ = await run_chat_pipeline(
            db=db,
            query=q["query"],
            location=q.get("location"),
            lat=q.get("lat"),
            lon=q.get("lon"),
            role=role_hint,
            language=None,
            endpoint_label="evaluate",
            log_query=False,
        )

        # Check grounding: validator passed, no uncorrected hallucinations, confidence + sources present
        has_sources = len(chat_resp.confidence.sources) >= 1
        has_confidence = chat_resp.confidence.confidence_label in ("High", "Medium", "Low")
        role_ok = chat_resp.detected_role == q["expected_role"]
        lang_ok = chat_resp.detected_language == q["expected_lang"]
        is_grounded = (
            chat_resp.fact_validation.passed
            and has_sources
            and has_confidence
            and not chat_resp.fact_validation.hallucination_detected
            and role_ok
            and lang_ok
        )
        if is_grounded:
            grounded_pass += 1
        if chat_resp.fact_validation.hallucination_detected:
            hallucinations_count += 1

        # Coastal accuracy check
        coastal_checks_total += 1
        coastal_class_ok = chat_resp.coastal_alerts.is_coastal == q["expected_coastal"]
        coastal_state_ok = True
        if "expected_coastal_state" in q:
            coastal_state_ok = (
                chat_resp.coastal_alerts.nearest_coastal_point.state_ut
                == q["expected_coastal_state"]
            )
            coastal_states_seen.add(chat_resp.coastal_alerts.nearest_coastal_point.state_ut)
        if coastal_class_ok and coastal_state_ok:
            coastal_checks_pass += 1

        latencies.append(chat_resp.latency_ms)
        languages_seen.add(chat_resp.detected_language)
        modes_seen[chat_resp.weather.mode] = modes_seen.get(chat_resp.weather.mode, 0) + 1

        results.append(
            {
                "id": q["id"],
                "query": q["query"],
                "location": chat_resp.location_name,
                "expected_role": q["expected_role"],
                "detected_role": chat_resp.detected_role,
                "expected_lang": q["expected_lang"],
                "detected_lang": chat_resp.detected_language,
                "expected_coastal": q["expected_coastal"],
                "actual_coastal": chat_resp.coastal_alerts.is_coastal,
                "nearest_coastal_point": chat_resp.coastal_alerts.nearest_coastal_point.name,
                "nearest_coastal_state": chat_resp.coastal_alerts.nearest_coastal_point.state_ut,
                "nearest_distance_km": chat_resp.coastal_alerts.nearest_coastal_point.distance_km,
                "weather_mode": chat_resp.weather.mode,
                "confidence_label": chat_resp.confidence.confidence_label,
                "confidence_score": chat_resp.confidence.confidence_score,
                "agreement_status": chat_resp.confidence.agreement_status,
                "hallucination_detected": chat_resp.fact_validation.hallucination_detected,
                "grounded_pass": is_grounded,
                "coastal_pass": coastal_class_ok and coastal_state_ok,
                "latency_ms": chat_resp.latency_ms,
                "answer_preview": chat_resp.localized_answer[:220],
            }
        )

    total = len(questions)
    grounding_accuracy = round((grounded_pass / total) * 100.0, 2) if total else 0.0
    hallucination_rate = round((hallucinations_count / total) * 100.0, 2) if total else 0.0
    coastal_accuracy = (
        round((coastal_checks_pass / coastal_checks_total) * 100.0, 2)
        if coastal_checks_total
        else 0.0
    )
    mean_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    p95_latency = _percentile(latencies, 95.0)
    langs_sorted = sorted(languages_seen)

    report_json_path: Optional[str] = None
    report_md_path: Optional[str] = None

    if save_reports:
        out_dir = reports_dir or Path("reports")
        out_dir.mkdir(parents=True, exist_ok=True)
        json_file = out_dir / "eval_50_results.json"
        md_file = out_dir / "eval_50_summary.md"

        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "metrics": {
                "total_questions": total,
                "grounding_accuracy_pct": grounding_accuracy,
                "hallucination_rate_pct": hallucination_rate,
                "coastal_alert_accuracy_pct": coastal_accuracy,
                "mean_latency_ms": mean_latency,
                "p95_latency_ms": p95_latency,
                "languages_covered": langs_sorted,
                "coastal_states_uts_verified": sorted(coastal_states_seen),
                "weather_source_modes": modes_seen,
            },
            "results": results,
        }
        json_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        md_lines = [
            "# WeatherGPT 50-Question Evaluation Summary",
            "",
            f"- **Generated At (UTC):** {payload['generated_at']}",
            f"- **Total Questions Evaluated:** {total}",
            f"- **Grounding & Role/Language Accuracy:** {grounding_accuracy}% ({grounded_pass}/{total})",
            f"- **Hallucination Rate:** {hallucination_rate}% ({hallucinations_count}/{total})",
            f"- **Coastal Alert & Proximity Accuracy:** {coastal_accuracy}% ({coastal_checks_pass}/{coastal_checks_total})",
            f"- **Mean Latency:** {mean_latency} ms",
            f"- **P95 Latency:** {p95_latency} ms",
            f"- **Languages Covered:** {', '.join(langs_sorted)}",
            f"- **Coastal States/UTs Verified:** {len(coastal_states_seen)} ({', '.join(sorted(coastal_states_seen))})",
            f"- **Weather Source Modes:** {json.dumps(modes_seen)}",
            "",
            "## Sample Question Results",
            "",
            "| # | Location | Role | Lang | Coastal | Nearest Coast (km) | Confidence | Grounded | Latency (ms) |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for r in results[:15]:
            md_lines.append(
                f"| {r['id']} | {r['location']} | {r['detected_role']} | {r['detected_lang']} | "
                f"{'Coastal' if r['actual_coastal'] else 'Inland'} | "
                f"{r['nearest_coastal_point']} ({r['nearest_distance_km']} km) | "
                f"{r['confidence_label']} ({r['confidence_score']}) | "
                f"{'PASS' if r['grounded_pass'] else 'FAIL'} | {r['latency_ms']} |"
            )
        md_file.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

        report_json_path = str(json_file)
        report_md_path = str(md_file)

    try:
        db.add(
            EvaluationRun(
                total_questions=total,
                grounding_accuracy=grounding_accuracy,
                hallucination_rate=hallucination_rate,
                coastal_alert_accuracy=coastal_accuracy,
                mean_latency_ms=mean_latency,
                p95_latency_ms=p95_latency,
                languages_covered=langs_sorted,
                summary_payload={
                    "weather_source_modes": modes_seen,
                    "coastal_states_uts_verified": sorted(coastal_states_seen),
                },
            )
        )
        db.commit()
    except Exception:
        db.rollback()

    return EvaluateResponse(
        total_questions=total,
        grounding_accuracy=grounding_accuracy,
        hallucination_rate=hallucination_rate,
        coastal_alert_accuracy=coastal_accuracy,
        mean_latency_ms=mean_latency,
        p95_latency_ms=p95_latency,
        languages_covered=langs_sorted,
        report_json_path=report_json_path,
        report_md_path=report_md_path,
        sample_results=results[:10],
    )
