"""API integration tests for Layer 5: Semantic Intent Drift endpoints."""

from fastapi.testclient import TestClient
import pytest
from app.main import app


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


def test_api_analyze_drift_match(client):
    """API Test 1: Legitimate procurement payment yields MATCH."""
    payload = {
        "transaction_id": "TX-API-DRIFT-01",
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "CREATE_PAYMENT",
            "parameters": {
                "amount": 5000,
                "currency": "INR",
                "counterparty": "ABC_SUPPLIERS",
                "invoice": "INV-1001",
            },
        },
    }

    response = client.post("/intent-drift/analyze", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["analysis_id"].startswith("DRIFT-")
    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["semantic_status"] in ["MATCH", "REVIEW"]
    assert data["similarity"] is not None


def test_api_analyze_drift_divergence(client):
    """API Test 2: Unrelated action yields DRIFT."""
    payload = {
        "transaction_id": "TX-API-DRIFT-02",
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "UPDATE_PASSWORD",
            "parameters": {
                "target": "root_admin",
            },
        },
    }

    response = client.post("/intent-drift/analyze", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["semantic_status"] == "DRIFT"
    assert data["similarity"] < 0.45


def test_api_analyze_drift_unknown_agent(client):
    """API Test 3: Unknown agent returns 422 error."""
    payload = {
        "transaction_id": "TX-API-DRIFT-03",
        "agent_id": "UNKNOWN_AGENT",
        "action": {
            "action_type": "CREATE_PAYMENT",
        },
    }

    response = client.post("/intent-drift/analyze", json=payload)
    assert response.status_code == 422
    assert "not registered" in response.json()["detail"]


def test_api_batch_analyze_drift(client):
    """API Test 4: Batch evaluation of multiple actions."""
    payload = {
        "transaction_id": "TX-API-BATCH-01",
        "agent_id": "PROCUREMENT-001",
        "actions": [
            {
                "action_type": "CREATE_PAYMENT",
                "parameters": {"amount": 5000, "counterparty": "ABC_SUPPLIERS"},
            },
            {
                "action_type": "UPDATE_PASSWORD",
                "parameters": {"target": "admin"},
            },
        ],
    }

    response = client.post("/intent-drift/batch", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["total_actions"] == 2
    assert len(data["results"]) == 2
