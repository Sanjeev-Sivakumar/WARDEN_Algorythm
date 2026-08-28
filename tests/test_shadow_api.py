"""API integration tests for Pillar 9 — Shadow Ledger routes."""

from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_get_shadow_state():
    """Test GET /shadow-ledger/state."""
    response = client.get("/shadow-ledger/state")
    assert response.status_code == 200
    data = response.json()
    assert "accounts" in data
    assert "PROCUREMENT_ACCOUNT" in data["accounts"]


def test_api_simulate_payment():
    """Test POST /shadow-ledger/simulate with CREATE_PAYMENT."""
    payload = {
        "transaction_id": "TX-API-SHAD-01",
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
        },
    }

    response = client.post("/shadow-ledger/simulate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["simulation_status"] == "SIMULATED"
    assert data["impact"]["financial_delta"] == -5000.0
    assert "before_state_hash" in data
    assert "after_state_hash" in data
