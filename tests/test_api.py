from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import api.main as api


client = TestClient(api.app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_classification_requires_api_key(monkeypatch):
    monkeypatch.setattr(api, "CLASSIFY_API_KEY", "test-classify-key")
    response = client.post(
        "/api/classify",
        json={"message": "Light don go since morning"},
        headers={"X-API-Key": "wrong"},
    )
    assert response.status_code == 401


def test_classification_returns_ticket_shape(monkeypatch):
    monkeypatch.setattr(api, "CLASSIFY_API_KEY", "test-classify-key")
    mocked_result = {
        "category": "outage_report",
        "summary": "Customer reports a power outage.",
        "sentiment": "urgent",
        "language_detected": "Pidgin",
        "response_message": "Sorry about the outage. Your reference is {TICKET_ID}.",
        "escalate": False,
        "escalation_reason": None,
    }
    with patch("api.main.classify_complaint", new_callable=AsyncMock) as classify:
        classify.return_value = mocked_result
        response = client.post(
            "/api/classify",
            json={"message": "Light don go since morning"},
            headers={"X-API-Key": "test-classify-key"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["category"] == "outage_report"
    assert payload["priority"] == "CRITICAL"
    assert payload["ticket_id"].startswith("TKT-")
    assert payload["ticket_id"] in payload["response_preview"]
    classify.assert_awaited_once()


def test_ticket_feed_rejects_bad_key(monkeypatch):
    monkeypatch.setattr(api, "OPS_API_KEY", "test-ops-key")
    response = client.get("/api/tickets", headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_twilio_webhook_rejects_invalid_signature(monkeypatch):
    monkeypatch.setattr(api, "TWILIO_AUTH_TOKEN", "test-twilio-token")
    monkeypatch.setattr(api, "PUBLIC_WEBHOOK_URL", "https://example.test/webhook/whatsapp")
    response = client.post(
        "/webhook/whatsapp",
        data={"Body": "Light don go", "From": "whatsapp:+2340000000000"},
        headers={"X-Twilio-Signature": "invalid"},
    )
    assert response.status_code == 403
