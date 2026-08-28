"""API integration tests for central /warden routes."""

from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_warden_metrics():
    """Test GET /warden/metrics."""
    response = client.get("/warden/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "total_transactions" in data
    assert "allowed_transactions" in data
    assert "blocked_transactions" in data


def test_api_warden_evaluate_allow():
    """Test POST /warden/evaluate with normal compliant payment."""
    payload = {
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
            "description": "Invoice INV-1001 payment to approved supplier ABC Suppliers",
        },
    }

    response = client.post("/warden/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["final_decision"] == "ALLOW"
    assert data["risk_score"] < 30.0
    assert "pillar_results" in data
    assert "total_processing_time_ms" in data


def test_api_warden_evaluate_block_unauthorized():
    """Test POST /warden/evaluate with rogue unauthorized agent."""
    payload = {
        "agent_id": "ROGUE_UNKNOWN_AGENT",
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
        },
    }

    response = client.post("/warden/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["final_decision"] == "BLOCK"
