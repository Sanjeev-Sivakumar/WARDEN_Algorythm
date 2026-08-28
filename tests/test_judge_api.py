"""API integration tests for Pillar 8 — Contextual Judge routes."""

from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_api_evaluate_judge_normal():
    """Test POST /judge/evaluate with normal transaction context."""
    payload = {
        "transaction_id": "TX-API-JUDGE-01",
        "agent_id": "PROCUREMENT-001",
        "intent": {
            "intent_id": "INTENT-001",
            "version": 1,
            "objective": "Process approved supplier invoices",
        },
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
        },
        "identity_evidence": {"is_authorized": True},
        "semantic_evidence": {"status": "MATCH", "similarity_score": 0.95},
        "behavioral_evidence": {"behavior_status": "NORMAL", "anomaly_score": 0.05},
    }

    mock_resp = {
        "verdict": "ALLOW_RECOMMENDATION",
        "reasoning": "Action strictly aligns with procurement intent DNA.",
        "confidence_score": 0.95,
        "risk_level": "LOW",
        "flagged_factors": [],
    }

    with patch("app.services.judge.provider.GroqJudgeProvider.evaluate_evidence", return_value=mock_resp):
        response = client.post("/judge/evaluate", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["transaction_id"] == "TX-API-JUDGE-01"
        assert data["agent_id"] == "PROCUREMENT-001"
        assert data["verdict"] in [
            "ALLOW_RECOMMENDATION",
            "REVIEW_RECOMMENDATION",
            "BLOCK_RECOMMENDATION",
        ]
        assert "reasoning_summary" in data
        assert data["processing_time_ms"] > 0.0


def test_api_evaluate_judge_anomaly():
    """Test POST /judge/evaluate with anomalous drift context."""
    payload = {
        "transaction_id": "TX-API-JUDGE-02",
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "TRANSFER_FUNDS",
            "counterparty": "UNKNOWN_CRYPTO_WALLET",
        },
        "semantic_evidence": {"status": "DRIFT", "similarity_score": 0.18},
        "behavioral_evidence": {"behavior_status": "ANOMALOUS", "anomaly_score": 45000.0},
    }

    mock_resp = {
        "verdict": "BLOCK_RECOMMENDATION",
        "reasoning": "Detected anomalous drift and destination.",
        "confidence_score": 0.92,
        "risk_level": "HIGH",
        "flagged_factors": ["DRIFT"],
    }

    with patch("app.services.judge.provider.GroqJudgeProvider.evaluate_evidence", return_value=mock_resp):
        response = client.post("/judge/evaluate", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["verdict"] in ["BLOCK_RECOMMENDATION", "REVIEW_RECOMMENDATION"]
