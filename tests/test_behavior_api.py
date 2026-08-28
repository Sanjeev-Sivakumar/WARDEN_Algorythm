"""API integration tests for Layer 6 — Behavioral Monitoring routes."""

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_analyze_behavior_normal():
    """Test POST /behavior/analyze with normal action sequence."""
    base_time = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    actions = []
    for i in range(10):
        actions.append({
            "action_type": "READ_INVOICE" if i % 2 == 0 else "CREATE_PAYMENT",
            "amount": float(5000 + i * 200),
            "timestamp": (base_time + timedelta(seconds=i * 120)).isoformat(),
            "tool": "invoice_reader" if i % 2 == 0 else "payment_tool",
            "counterparty": "ABC_SUPPLIERS",
            "counterparty_category": "APPROVED_SUPPLIER",
        })

    payload = {
        "transaction_id": "TX-API-BEHAV-01",
        "agent_id": "PROCUREMENT-001",
        "recent_actions": actions,
        "window_size": 10,
    }

    response = client.post("/behavior/analyze", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["transaction_id"] == "TX-API-BEHAV-01"
    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["behavior_status"] in ["NORMAL", "ANOMALOUS"]
    assert "anomaly_score" in data
    assert "threshold" in data
    assert "feature_summary" in data


def test_api_analyze_behavior_anomaly():
    """Test POST /behavior/analyze with anomalous burst actions."""
    base_time = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    actions = []
    for i in range(10):
        actions.append({
            "action_type": "CREATE_PAYMENT",
            "amount": float(5000000),
            "timestamp": (base_time + timedelta(seconds=i * 1.0)).isoformat(),
            "tool": "payment_tool",
            "counterparty": "UNKNOWN_NODE",
            "counterparty_category": "EXTERNAL",
        })

    payload = {
        "transaction_id": "TX-API-BEHAV-02",
        "agent_id": "PROCUREMENT-001",
        "recent_actions": actions,
    }

    response = client.post("/behavior/analyze", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["behavior_status"] == "ANOMALOUS"
    assert data["anomaly_score"] > data["threshold"]


def test_api_get_behavior_baseline_metadata():
    """Test GET /behavior/baselines/{agent_id} returns calibrated metadata."""
    response = client.get("/behavior/baselines/PROCUREMENT-001")
    assert response.status_code == 200
    data = response.json()

    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["input_dim"] == 24
    assert data["latent_dim"] == 8
    assert data["threshold_value"] > 0.0
    assert "feature_names" in data
