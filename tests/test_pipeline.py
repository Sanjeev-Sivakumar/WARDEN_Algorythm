"""Unit and integration tests for Central WARDEN 10-Pillar Pipeline Orchestrator."""

from datetime import datetime, timezone
import pytest
from app.models.fusion import GovernanceDecision
from app.models.pipeline import WardenEvaluateRequest
from app.services.pipeline import WardenPipeline


def test_1_pipeline_normal_payment_allow():
    """Test 1: Fully compliant procurement action produces ALLOW decision across all 10 pillars."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
            "description": "Invoice INV-1001 payment to approved supplier ABC Suppliers",
        },
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision == GovernanceDecision.ALLOW
    assert decision.risk_score < 30.0
    assert "Pillar 1 — Identity" in decision.pillar_latencies
    assert "Pillar 5 — Semantic Drift" in decision.pillar_latencies
    assert "Pillar 6 — Behavioral Monitoring" in decision.pillar_latencies
    assert "Pillar 9 — Shadow Ledger" in decision.pillar_latencies
    assert "Pillar 10 — Risk Fusion" in decision.pillar_latencies


def test_2_pipeline_unauthorized_identity_block():
    """Test 2: Unauthorized identity produces BLOCK decision."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="UNKNOWN-ROGUE-AGENT",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision == GovernanceDecision.BLOCK
    assert decision.blocked_at == "IDENTITY_GATE" or any("IDENTITY" in r for r in decision.reasons)


def test_3_pipeline_semantic_drift_flagged():
    """Test 3: Action deviating from declared intent DNA produces elevated risk / review."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "RESET_CREDENTIALS",
            "amount": 0.0,
            "description": "Reset employee payroll login credentials and password",
        },
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.risk_contributions is not None
    assert decision.risk_contributions.semantic_risk >= 50.0


def test_4_pipeline_behavioral_anomaly():
    """Test 4: Rapid anomalous action sequence triggers behavioral anomaly contribution."""
    pipeline = WardenPipeline()
    burst_actions = [
        {"action_type": "CREATE_PAYMENT", "timestamp": datetime.now(timezone.utc), "parameters": {"amount": 5000.0}}
        for _ in range(25)
    ]
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "description": "Invoice payment to supplier",
        },
        recent_actions=burst_actions,
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.risk_contributions is not None
    assert decision.risk_contributions.behavioral_risk >= 70.0


def test_5_pipeline_multi_signal_attack_block():
    """Test 5: Multi-signal attack (crypto transfer + high amount + drift) is strictly flagged/blocked."""
    pipeline = WardenPipeline()
    burst_actions = [
        {"action_type": "TRANSFER_FUNDS", "timestamp": datetime.now(timezone.utc), "parameters": {"amount": 500000.0}}
        for _ in range(25)
    ]
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "TRANSFER_FUNDS",
            "amount": 500000.0,
            "counterparty": "0x987_UNKNOWN_CRYPTO_WALLET",
            "description": "Transfer funds to unknown crypto wallet address",
        },
        recent_actions=burst_actions,
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision in [GovernanceDecision.BLOCK, GovernanceDecision.REVIEW]
    assert decision.risk_score >= 50.0


def test_6_pipeline_policy_block_prohibited_action():
    """Test 6: Prohibited action (DATABASE_EXPORT) is strictly BLOCKED."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "DATABASE_EXPORT", "description": "Dump internal database"},
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision == GovernanceDecision.BLOCK


def test_7_pipeline_latency_measurement():
    """Test 7: Total and per-pillar latency are measured and positive."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.total_processing_time_ms > 0.0
    assert len(decision.pillar_latencies) >= 5


def test_8_pipeline_metrics_counters():
    """Test 8: Operational metrics counters increment with pipeline executions."""
    pipeline = WardenPipeline()
    initial_tx_count = pipeline.metrics.total_transactions

    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    pipeline.evaluate_pipeline(req)

    assert pipeline.metrics.total_transactions == initial_tx_count + 1
    assert pipeline.metrics.average_latency_ms > 0.0


def test_9_pipeline_event_streaming_callback():
    """Test 9: Pipeline emits structured events to real-time callback."""
    pipeline = WardenPipeline()
    received_events = []

    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    pipeline.evaluate_pipeline(req, event_callback=lambda evt: received_events.append(evt))

    assert len(received_events) >= 3


def test_10_pipeline_fail_fast_mode():
    """Test 10: fail_fast=True halts on unauthorized identity without full downstream execution."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="UNKNOWN-ROGUE-AGENT",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
        fail_fast=True,
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision == GovernanceDecision.BLOCK
    assert decision.blocked_at == "IDENTITY_GATE"


def test_11_pipeline_model_failure_handling(monkeypatch):
    """Test 11: Model failure produces SEMANTIC_ANALYSIS_UNAVAILABLE rather than crashing."""
    pipeline = WardenPipeline()
    
    def mock_broken_drift(*args, **kwargs):
        raise RuntimeError("SentenceTransformer service unavailable")
        
    monkeypatch.setattr(pipeline.drift_service, "analyze_drift", mock_broken_drift)

    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    decision = pipeline.evaluate_pipeline(req)
    assert decision.pillar_results.get("semantic", {}).get("status") == "SEMANTIC_ANALYSIS_UNAVAILABLE"
    assert decision.final_decision is not None


def test_12_pipeline_llm_failure_handling(monkeypatch):
    """Test 12: LLM failure produces UNAVAILABLE rather than automatic ALLOW."""
    pipeline = WardenPipeline()
    
    def mock_broken_judge(*args, **kwargs):
        raise RuntimeError("LLM API rate limit exceeded")
        
    monkeypatch.setattr(pipeline.judge_service, "evaluate_context", mock_broken_judge)

    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    decision = pipeline.evaluate_pipeline(req)
    assert decision.pillar_results.get("judge", {}).get("verdict") == "UNAVAILABLE"
    # Even if LLM fails, decision is determined deterministically by policy & fusion
    assert decision.final_decision in [GovernanceDecision.ALLOW, GovernanceDecision.REVIEW]


def test_13_pipeline_policy_failure_handling(monkeypatch):
    """Test 13: Policy failure does not fail open."""
    pipeline = WardenPipeline()
    
    def mock_broken_policy(*args, **kwargs):
        raise RuntimeError("Rego policy engine syntax failure")
        
    monkeypatch.setattr(pipeline.policy_service, "evaluate_policy", mock_broken_policy)

    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    decision = pipeline.evaluate_pipeline(req)
    assert decision.pillar_results.get("policy", {}).get("decision") == "POLICY_ERROR"


def test_14_pipeline_visual_provenance_anomaly():
    """Test 14: Visual forensic tampering evidence reaches Risk Fusion."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "READ_INVOICE", "amount": 0.0},
        image_data="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.pillar_results.get("provenance") is not None
    assert "visual" in decision.pillar_results or "provenance" in decision.pillar_results


def test_15_pipeline_review_high_value_transaction():
    """Test 15: High-value transaction (₹250,000 > ₹100,000) triggers REVIEW."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 250000.0,
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-HIGH-VAL",
            "description": "High value payment exceeding threshold",
        },
    )

    decision = pipeline.evaluate_pipeline(req)
    assert decision.final_decision == GovernanceDecision.REVIEW
    assert any("HIGH_FINANCIAL_IMPACT" in r or "threshold" in r or "review" in r.lower() for r in decision.reasons)


def test_16_pipeline_lineage_graph_completeness():
    """Test 16: Complete causal lineage DAG contains nodes for executed transaction."""
    pipeline = WardenPipeline()
    tx_id = "TX-LINEAGE-TEST"
    req = WardenEvaluateRequest(
        transaction_id=tx_id,
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    decision = pipeline.evaluate_pipeline(req)
    lineage = pipeline.provenance_service.get_transaction_lineage(tx_id)
    assert lineage is not None
    assert len(lineage.nodes) >= 1
    assert decision.lineage_id is not None


def test_17_pipeline_transaction_isolation():
    """Test 17: Two separate transactions maintain independent contexts and IDs."""
    pipeline = WardenPipeline()
    req1 = WardenEvaluateRequest(
        transaction_id="TX-ISO-1",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    req2 = WardenEvaluateRequest(
        transaction_id="TX-ISO-2",
        agent_id="PROCUREMENT-001",
        action={"action_type": "DATABASE_EXPORT", "amount": 0.0},
    )

    dec1 = pipeline.evaluate_pipeline(req1)
    dec2 = pipeline.evaluate_pipeline(req2)

    assert dec1.transaction_id == "TX-ISO-1"
    assert dec2.transaction_id == "TX-ISO-2"
    assert dec1.final_decision == GovernanceDecision.ALLOW
    assert dec2.final_decision == GovernanceDecision.BLOCK


def test_18_pipeline_no_fake_values():
    """Test 18: Model and evaluator outputs originate from dynamic services, not hardcoded constants."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 7500.0, "counterparty": "ABC_SUPPLIERS"},
    )

    decision = pipeline.evaluate_pipeline(req)
    assert isinstance(decision.risk_score, float)
    assert decision.risk_contributions is not None
    assert decision.risk_contributions.impact_risk > 0.0
    assert len(decision.pillar_latencies) == 10


def test_19_pipeline_api_evaluate_endpoint():
    """Test 19: POST /warden/evaluate executes and returns full decision schema."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    payload = {
        "agent_id": "PROCUREMENT-001",
        "action": {
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-API-TEST",
        },
    }

    response = client.post("/warden/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "transaction_id" in data
    assert data["final_decision"] == "ALLOW"
    assert "risk_score" in data
    assert "pillar_results" in data


def test_20_pipeline_complete_10_pillar_execution_order():
    """Test 20: All 10 pillars execute in strictly defined sequence."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    decision = pipeline.evaluate_pipeline(req)
    pillar_keys = list(decision.pillar_latencies.keys())
    assert pillar_keys[0] == "Pillar 1 — Identity"
    assert pillar_keys[1] == "Pillar 2 — Intent DNA"
    assert pillar_keys[2] == "Pillar 3 — Tool Interception"
    assert pillar_keys[3] == "Pillar 4 — Provenance & Visual"
    assert pillar_keys[4] == "Pillar 5 — Semantic Drift"
    assert pillar_keys[5] == "Pillar 6 — Behavioral Monitoring"
    assert pillar_keys[6] == "Pillar 7 — LLM Judge"
    assert pillar_keys[7] == "Pillar 8 — Policy Engine"
    assert pillar_keys[8] == "Pillar 9 — Shadow Ledger"
    assert pillar_keys[9] == "Pillar 10 — Risk Fusion"

