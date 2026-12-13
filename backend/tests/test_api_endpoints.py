"""FastAPI endpoint integration tests."""

from __future__ import annotations


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["coastal_points_count"] >= 60
    assert data["active_coastal_alerts_count"] >= 10
    assert data["bulletins_count"] >= 7


def test_weather_and_coastal_endpoints(client):
    w_resp = client.get("/api/v1/weather", params={"location": "Bengaluru", "role": "farmer"})
    assert w_resp.status_code == 200
    w_data = w_resp.json()
    assert w_data["weather"]["location_name"] == "Bengaluru"
    assert len(w_data["weather"]["daily_10_day"]) == 10
    assert len(w_data["cards"]) == 5
    assert w_data["confidence_label"] in ("High", "Medium", "Low")

    c_resp = client.get("/api/v1/alerts/coastal", params={"location": "Port Blair", "role": "fisherman"})
    assert c_resp.status_code == 200
    c_data = c_resp.json()
    assert c_data["is_coastal"] is True
    assert c_data["nearest_coastal_point"]["state_ut"] == "Andaman and Nicobar Islands"


def test_chat_and_rag_ingest(client):
    ingest_resp = client.post(
        "/api/v1/rag/ingest",
        json={
            "bulletins": [
                {
                    "bulletin_code": "TEST-BUL-01",
                    "title": "Test Mysuru Agromet Advisory",
                    "source": "IMD Test Bulletin",
                    "category": "general",
                    "severity": "yellow",
                    "region": "Mysuru",
                    "state_ut": "Karnataka",
                    "content": "Light evening rain expected in Mysuru; farmers advised to pause spraying.",
                    "tags": ["mysuru", "farmer", "spraying"],
                }
            ]
        },
    )
    assert ingest_resp.status_code == 200
    assert ingest_resp.json()["ingested_count"] == 1

    chat_resp = client.post(
        "/api/v1/chat",
        json={"query": "Can I spray pesticides in Mysuru today?", "location": "Mysuru", "role": "farmer"},
    )
    assert chat_resp.status_code == 200
    c_data = chat_resp.json()
    assert c_data["detected_role"] == "farmer"
    assert c_data["fact_validation"]["hallucination_detected"] is False
    assert len(c_data["bulletins"]) >= 1

    assert "MyMemory" in client.get("/health").json()["translation_provider"]
    assert client.post("/api/v1/voice-chat", json={"query": "Hello"}).status_code == 404


def test_evaluate_endpoint_subset(client):
    resp = client.post("/api/v1/evaluate", json={"max_questions": 5, "save_reports": False})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_questions"] == 5
    assert data["hallucination_rate"] == 0.0
    assert data["grounding_accuracy"] >= 80.0
