"""SQLAlchemy ORM models for WeatherGPT (Tier 4 Data & Storage)."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Declarative base class."""


class NormalizedForecast(Base):
    """Normalized multi-source weather & AQI snapshots cached in PostgreSQL."""

    __tablename__ = "normalized_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_key: Mapped[str] = mapped_column(String(160), index=True)
    location_name: Mapped[str] = mapped_column(String(160))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    source_name: Mapped[str] = mapped_column(String(80))
    source_mode: Mapped[str] = mapped_column(String(32), default="live")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONVariant)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class OfficialBulletin(Base):
    """Official weather, cyclone, marine, and coastal bulletins for RAG retrieval."""

    __tablename__ = "official_bulletins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bulletin_code: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(64), index=True)  # cyclone, marine, heavy_rain, heatwave, aqi, general
    severity: Mapped[str] = mapped_column(String(32), index=True)  # red, orange, yellow, green, advisory
    region: Mapped[str] = mapped_column(String(120), index=True)
    state_ut: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    sea_basin: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # Arabian Sea, Bay of Bengal, Island
    content: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSONVariant, default=list)
    embedding_json: Mapped[list[float]] = mapped_column(JSONVariant, default=list)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class CoastalPoint(Base):
    """Reference coastal monitoring/port/harbour locations across all 13 coastal states/UTs of India."""

    __tablename__ = "coastal_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_code: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    state_ut: Mapped[str] = mapped_column(String(120), index=True)
    territory_type: Mapped[str] = mapped_column(String(16))  # state | ut
    sea_basin: Mapped[str] = mapped_column(String(64), index=True)  # Arabian Sea | Bay of Bengal | Andaman Sea | Lakshadweep Sea
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    zone_description: Mapped[str] = mapped_column(String(255), default="")

    alerts: Mapped[list["CoastalAlert"]] = relationship(
        back_populates="coastal_point", cascade="all, delete-orphan"
    )


class CoastalAlert(Base):
    """Active/recent coastal, marine, high-wave, cyclone, and fisherman advisories."""

    __tablename__ = "coastal_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_code: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    coastal_point_id: Mapped[int] = mapped_column(ForeignKey("coastal_points.id"), index=True)
    state_ut: Mapped[str] = mapped_column(String(120), index=True)
    sea_basin: Mapped[str] = mapped_column(String(64))
    alert_type: Mapped[str] = mapped_column(String(64), index=True)  # high_wave, cyclone_watch, squally_weather, fisherman_warning, storm_surge, coastal_advisory
    severity: Mapped[str] = mapped_column(String(32))  # Red, Orange, Yellow, Green
    headline: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    wave_height_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_gust_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fishermen_advisory: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(120))
    source_mode: Mapped[str] = mapped_column(String(32), default="seeded_official")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    coastal_point: Mapped[CoastalPoint] = relationship(back_populates="alerts")


class QueryLog(Base):
    """Audit log of chat queries with grounding and latency metrics."""

    __tablename__ = "query_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    endpoint: Mapped[str] = mapped_column(String(64))
    query_text: Mapped[str] = mapped_column(Text)
    detected_language: Mapped[str] = mapped_column(String(16))
    detected_role: Mapped[str] = mapped_column(String(32))
    location_name: Mapped[str] = mapped_column(String(160))
    confidence_label: Mapped[str] = mapped_column(String(16))
    confidence_score: Mapped[float] = mapped_column(Float)
    hallucination_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[float] = mapped_column(Float)
    sources_used: Mapped[list[str]] = mapped_column(JSONVariant, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class EvaluationRun(Base):
    """Persisted 50-question evaluation summary runs."""

    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    total_questions: Mapped[int] = mapped_column(Integer)
    grounding_accuracy: Mapped[float] = mapped_column(Float)
    hallucination_rate: Mapped[float] = mapped_column(Float)
    coastal_alert_accuracy: Mapped[float] = mapped_column(Float)
    mean_latency_ms: Mapped[float] = mapped_column(Float)
    p95_latency_ms: Mapped[float] = mapped_column(Float)
    languages_covered: Mapped[list[str]] = mapped_column(JSONVariant, default=list)
    summary_payload: Mapped[dict[str, Any]] = mapped_column(JSONVariant)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
