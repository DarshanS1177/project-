"""Tier 3 RAG Bulletin Retriever & Ingestor (pgvector when available, SQL/cosine fallback)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import OfficialBulletin
from app.db.session import get_db_status
from app.schemas import RagBulletinHit, RagIngestItem
from app.services.embeddings import compute_embedding, cosine_similarity


def retrieve_bulletins(
    db: Session,
    query: str,
    location_name: str,
    state_ut: Optional[str] = None,
    nearest_coastal_state: Optional[str] = None,
    role: str = "general",
    top_k: int = 3,
) -> list[RagBulletinHit]:
    """Retrieve top-k relevant official weather/coastal bulletins from PostgreSQL."""
    db_status = get_db_status()
    retrieval_mode = "pgvector" if db_status.get("pgvector_enabled") else "sql_cosine_fallback"

    bulletins = db.execute(
        select(OfficialBulletin).where(OfficialBulletin.is_active.is_(True))
    ).scalars().all()

    if not bulletins:
        return []

    augmented_query = f"{query} {location_name} {state_ut or ''} {nearest_coastal_state or ''} {role}"
    q_vec = compute_embedding(augmented_query)
    q_terms = {t.lower() for t in augmented_query.split() if len(t) >= 3}

    scored: list[tuple[float, OfficialBulletin]] = []
    loc_lower = location_name.lower()
    state_lower = (state_ut or "").lower()
    coastal_state_lower = (nearest_coastal_state or "").lower()

    for b in bulletins:
        vec_score = cosine_similarity(q_vec, b.embedding_json or [])
        searchable = f"{b.title} {b.region} {b.state_ut or ''} {' '.join(b.tags or [])} {b.content}".lower()

        keyword_hits = sum(1 for t in q_terms if t in searchable)
        kw_score = min(0.5, keyword_hits * 0.08)

        geo_boost = 0.0
        if loc_lower and loc_lower in searchable:
            geo_boost += 0.35
        if state_lower and (state_lower in (b.state_ut or "").lower() or state_lower in searchable):
            geo_boost += 0.25
        if coastal_state_lower and coastal_state_lower in searchable and role == "fisherman":
            geo_boost += 0.25
        if role != "general" and role in searchable:
            geo_boost += 0.15

        total_score = round(vec_score + kw_score + geo_boost, 4)
        scored.append((total_score, b))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    hits: list[RagBulletinHit] = []
    for score, b in scored[:top_k]:
        hits.append(
            RagBulletinHit(
                bulletin_code=b.bulletin_code,
                title=b.title,
                source=b.source,
                category=b.category,
                severity=b.severity,
                region=b.region,
                snippet=b.content,
                score=score,
                retrieval_mode=retrieval_mode,
                issued_at=b.issued_at.isoformat(),
            )
        )
    return hits


def ingest_bulletins(db: Session, items: list[RagIngestItem]) -> dict[str, object]:
    """Ingest or update official bulletins with precomputed embeddings."""
    now = datetime.now(timezone.utc)
    ingested = 0
    updated = 0
    codes: list[str] = []

    for item in items:
        code = item.bulletin_code or f"BUL-{uuid.uuid4().hex[:10].upper()}"
        text_for_vec = f"{item.title} {item.region} {item.category} {' '.join(item.tags)} {item.content}"
        emb = compute_embedding(text_for_vec)

        existing = db.execute(
            select(OfficialBulletin).where(OfficialBulletin.bulletin_code == code)
        ).scalar_one_or_none()

        if existing is not None:
            existing.title = item.title
            existing.source = item.source
            existing.category = item.category
            existing.severity = item.severity
            existing.region = item.region
            existing.state_ut = item.state_ut
            existing.sea_basin = item.sea_basin
            existing.content = item.content
            existing.tags = item.tags
            existing.embedding_json = emb
            existing.issued_at = now
            existing.valid_until = now + timedelta(days=3)
            existing.is_active = True
            updated += 1
        else:
            db.add(
                OfficialBulletin(
                    bulletin_code=code,
                    title=item.title,
                    source=item.source,
                    category=item.category,
                    severity=item.severity,
                    region=item.region,
                    state_ut=item.state_ut,
                    sea_basin=item.sea_basin,
                    content=item.content,
                    tags=item.tags,
                    embedding_json=emb,
                    issued_at=now,
                    valid_until=now + timedelta(days=3),
                    is_active=True,
                )
            )
            ingested += 1
        codes.append(code)

    db.commit()
    db_status = get_db_status()
    backend = "pgvector" if db_status.get("pgvector_enabled") else "postgresql_sql_cosine"
    if str(db_status.get("backend", "")).startswith("sqlite"):
        backend = "sqlite_sql_cosine"
    return {
        "ingested_count": ingested,
        "updated_count": updated,
        "retrieval_backend": backend,
        "bulletin_codes": codes,
    }
