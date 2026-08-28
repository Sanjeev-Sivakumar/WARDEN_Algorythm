"""API integration tests for Pillar 8 — Deterministic Policy Enforcement routes."""

from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_policy_health():
    """Test GET /policy/health endpoint."""
    response = client.get("/policy/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "HEALTHY"
    assert "policy_version" in data


def test_api_evaluate_policy_allow():
    """Test POST /policy/evaluate with fully compliant payload."""
    payload = {
        "transaction_id": "TX-API-POL-01",
        "agent_id": "PROCUREMENT-001",
        "identity": {"authorized": True},
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
        },
        "semantic": {"status": "MATCH"},
        "behavior": {"status": "NORMAL"},
    }

    response = client.post("/policy/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "ALLOW"
    assert "policy_analysis_id" in data
    assert data["processing_time_ms"] >= 0.0


def test_api_evaluate_policy_block():
    """Test POST /policy/evaluate with unauthorized identity."""
    payload = {
        "transaction_id": "TX-API-POL-02",
        "agent_id": "UNKNOWN_AGENT",
        "identity": {"authorized": False},
        "action": {"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    }

    response = client.post("/policy/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "BLOCK"
    assert "IDENTITY_NOT_AUTHORIZED" in data["violations"]
