"""Pydantic schemas for WeatherGPT Tier 1 Frontend Contracts and Tier 2/3 APIs."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


RoleType = Literal["farmer", "commuter", "fisherman", "coast_guard", "student", "general"]
ConfidenceLabel = Literal["High", "Medium", "Low"]


class HealthResponse(BaseModel):
    status: str
    app_name: str
    database_backend: str
    pgvector_enabled: bool
    coastal_points_count: int
    active_coastal_alerts_count: int
    bulletins_count: int
    translation_provider: str
    chat_mode: str
    timestamp: str


class SourceSnapshot(BaseModel):
    source_name: str
    source_mode: str  # live | cached | fallback
    fetched_at: str
    freshness: str  # fresh | stale
    age_seconds: float
    temp_c: float
    feels_like_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    wind_speed_kmh: float
    rain_probability_pct: float
    precipitation_mm: float
    condition: str
    aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None


class DailyForecastItem(BaseModel):
    date: str
    temp_max_c: float
    temp_min_c: float
    temp_mean_c: Optional[float] = None
    rain_probability_pct: float
    precipitation_mm: float
    wind_speed_max_kmh: float
    condition: str
    uv_index_max: Optional[float] = None
    sunrise: Optional[str] = None
    sunset: Optional[str] = None


class RoleGuidanceCard(BaseModel):
    role: RoleType
    title: str
    action: str
    reason: str
    urgency: str  # normal | caution | high


class NormalizedWeatherBundle(BaseModel):
    location_name: str
    latitude: float
    longitude: float
    state_ut: Optional[str] = None
    fetched_at: str
    freshness: str
    age_seconds: float
    temp_c: float
    feels_like_c: float
    humidity_pct: float
    wind_speed_kmh: float
    rain_probability_pct: float
    precipitation_mm: float
    condition: str
    aqi: int
    aqi_category: str
    pm25: float
    pm10: float
    uv_index: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    wind_gusts_kmh: Optional[float] = None
    sunrise: Optional[str] = None
    sunset: Optional[str] = None
    is_day: Optional[bool] = None
    daily_10_day: list[DailyForecastItem]
    sources: list[SourceSnapshot]
    mode: str  # live | partial_live | fallback | cached


class CoastalAlertItem(BaseModel):
    alert_code: str
    point_name: str
    state_ut: str
    sea_basin: str
    alert_type: str
    severity: str
    headline: str
    description: str
    wave_height_m: Optional[float] = None
    wind_gust_kmh: Optional[float] = None
    fishermen_advisory: str
    source: str
    source_mode: str
    issued_at: str
    valid_until: str


class NearestCoastalPointInfo(BaseModel):
    point_code: str
    name: str
    state_ut: str
    territory_type: str
    sea_basin: str
    latitude: float
    longitude: float
    distance_km: float
    bearing_deg: float
    bearing_compass: str
    zone_description: str


class CoastalAlertResponse(BaseModel):
    query_location: str
    latitude: float
    longitude: float
    is_coastal: bool
    classification: Literal["coastal", "inland"]
    threshold_km: float
    nearest_coastal_point: NearestCoastalPointInfo
    nearby_coastal_points: list[NearestCoastalPointInfo]
    active_alerts: list[CoastalAlertItem]
    role_guidance: str
    sources: list[str]
    timestamp: str
    disclaimer: str


class WeatherEndpointResponse(BaseModel):
    weather: NormalizedWeatherBundle
    confidence_label: ConfidenceLabel
    confidence_score: float
    agreement_status: str
    cards: list[RoleGuidanceCard]
    coastal_summary: CoastalAlertResponse
    disclaimer: str


class RagBulletinHit(BaseModel):
    bulletin_code: str
    title: str
    source: str
    category: str
    severity: str
    region: str
    snippet: str
    score: float
    retrieval_mode: str
    issued_at: str


class FactValidationResult(BaseModel):
    passed: bool
    hallucination_detected: bool
    checked_claims_count: int
    unsupported_claims: list[str]
    corrected: bool


class ConfidenceAttribution(BaseModel):
    confidence_label: ConfidenceLabel
    confidence_score: float
    agreement_status: str
    temp_spread_c: float
    rain_prob_spread_pct: float
    wind_spread_kmh: float
    sources: list[dict[str, Any]]
    disclaimer: str


class ChatHistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatHistoryTurn] = Field(default_factory=list, max_length=8)
    location: Optional[str] = Field(default=None, max_length=160)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lon: Optional[float] = Field(default=None, ge=-180, le=180)
    role: Optional[RoleType] = Field(default=None)
    language: Optional[str] = Field(default=None, max_length=16)


class SpeechRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    language: Literal["en", "hi", "kn", "mr", "pa", "te", "gu", "bn", "ta", "ml"]


class ChatResponse(BaseModel):
    answer: str
    localized_answer: str
    detected_language: str
    detected_role: RoleType
    location_name: str
    latitude: float
    longitude: float
    weather: NormalizedWeatherBundle
    coastal_alerts: CoastalAlertResponse
    bulletins: list[RagBulletinHit]
    fact_validation: FactValidationResult
    confidence: ConfidenceAttribution
    role_card: RoleGuidanceCard
    personal_alert: Optional[str] = None
    drafter_mode: str
    translation_mode: str
    latency_ms: float


class RagIngestItem(BaseModel):
    bulletin_code: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=255)
    source: str = Field(default="Official Bulletin")
    category: str = Field(default="general")
    severity: str = Field(default="advisory")
    region: str = Field(default="India")
    state_ut: Optional[str] = None
    sea_basin: Optional[str] = None
    content: str = Field(..., min_length=10)
    tags: list[str] = Field(default_factory=list)


class RagIngestRequest(BaseModel):
    bulletins: list[RagIngestItem] = Field(..., min_length=1)


class RagIngestResponse(BaseModel):
    ingested_count: int
    updated_count: int
    retrieval_backend: str
    bulletin_codes: list[str]


class EvaluateRequest(BaseModel):
    save_reports: bool = Field(default=True)
    max_questions: int = Field(default=50, ge=1, le=50)


class EvaluateResponse(BaseModel):
    total_questions: int
    grounding_accuracy: float
    hallucination_rate: float
    coastal_alert_accuracy: float
    mean_latency_ms: float
    p95_latency_ms: float
    languages_covered: list[str]
    report_json_path: Optional[str] = None
    report_md_path: Optional[str] = None
    sample_results: list[dict[str, Any]]
