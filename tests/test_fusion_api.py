"""API integration tests for Pillar 10 — Risk Fusion routes."""

from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_get_risk_fusion_config():
    """Test GET /risk-fusion/config."""
    response = client.get("/risk-fusion/config")
    assert response.status_code == 200
    data = response.json()
    assert "weights" in data
    assert "thresholds" in data
    assert data["fusion_policy_version"] == "WARDEN_FUSION_V1"


def test_api_evaluate_risk_fusion_allow():
    """Test POST /risk-fusion/evaluate with normal compliant context."""
    payload = {
        "transaction_id": "TX-API-FUS-01",
        "agent_id": "PROCUREMENT-001",
        "identity": {"authorized": True},
        "intent": {"intent_id": "INTENT-001", "version": 1},
        "action": {"action_type": "CREATE_PAYMENT", "amount": 5000.0},
        "semantic": {"status": "MATCH", "similarity_score": 0.94},
        "behavior": {"status": "NORMAL", "anomaly_score": 0.08},
        "judge": {"verdict": "ALLOW_RECOMMENDATION"},
        "policy": {"decision": "ALLOW"},
    }

    response = client.post("/risk-fusion/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "ALLOW"
    assert data["risk_score"] < 30.0
    assert "risk_contributions" in data
