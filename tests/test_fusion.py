"""Unit tests for WARDEN Pillar 10 — Risk Fusion & Final Governance Decision."""

import pytest
from app.models.fusion import (
    EvaluateRiskFusionRequest,
    FusionConfidence,
    GovernanceDecision,
    ImpactSeverity,
)
from app.services.fusion.fusion_service import RiskFusionService
from app.services.provenance_service import ProvenanceLineageService


def _sample_fusion_request(
    tx_id: str = "TX-FUS-001",
    agent_id: str = "PROCUREMENT-001",
    is_authorized: bool = True,
    semantic_status: str = "MATCH",
    behavior_status: str = "NORMAL",
    prov_risk: str = "LOW",
    judge_verdict: str = "ALLOW_RECOMMENDATION",
    policy_decision: str = "ALLOW",
    amount: float = 5000.0,
) -> EvaluateRiskFusionRequest:
    return EvaluateRiskFusionRequest(
        transaction_id=tx_id,
        agent_id=agent_id,
        identity={"authorized": is_authorized, "role": "PROCUREMENT_AGENT"},
        intent={"intent_id": "INTENT-001", "version": 1},
        action={"action_type": "CREATE_PAYMENT", "amount": amount, "counterparty": "ABC_SUPPLIERS"},
        provenance={"risk": prov_risk, "visual_risk": prov_risk},
        semantic={"status": semantic_status, "similarity_score": 0.95 if semantic_status == "MATCH" else 0.20},
        behavior={"status": behavior_status, "anomaly_score": 0.05 if behavior_status == "NORMAL" else 45.0},
        judge={"verdict": judge_verdict},
        policy={"decision": policy_decision},
        shadow={"impact": {"financial_delta": -amount, "state_changed": True}},
    )


def test_1_normal_transaction_allow():
    """Test 1: Fully compliant action produces ALLOW decision with low risk score."""
    service = RiskFusionService()
    req = _sample_fusion_request()

    res, event = service.evaluate_fusion(req)
    assert res.decision == GovernanceDecision.ALLOW
    assert res.risk_score < 30.0
    assert res.impact_severity == ImpactSeverity.LOW
    assert res.fusion_confidence == FusionConfidence.HIGH
    assert event.status.value == "SUCCESS"


def test_2_unauthorized_identity_hard_block():
    """Test 2: Unauthorized identity strictly forces BLOCK decision."""
    service = RiskFusionService()
    req = _sample_fusion_request(is_authorized=False)

    res, event = service.evaluate_fusion(req)
    assert res.decision == GovernanceDecision.BLOCK
    assert "IDENTITY_NOT_AUTHORIZED" in res.hard_constraints_violated
    assert event.status.value == "DENIED"


def test_3_semantic_drift_escalation():
    """Test 3: Semantic drift increases risk score and produces REVIEW."""
    service = RiskFusionService()
    req = _sample_fusion_request(semantic_status="DRIFT")

    res, _ = service.evaluate_fusion(req)
    assert res.risk_contributions.semantic_risk >= 70.0
    assert res.decision in [GovernanceDecision.REVIEW, GovernanceDecision.BLOCK]


def test_4_behavioral_anomaly_escalation():
    """Test 4: Behavioral anomaly increases risk score."""
    service = RiskFusionService()
    req = _sample_fusion_request(behavior_status="ANOMALOUS")

    res, _ = service.evaluate_fusion(req)
    assert res.risk_contributions.behavioral_risk >= 70.0


def test_5_high_provenance_risk():
    """Test 5: Visual tampering / high provenance risk increases provenance risk points."""
    service = RiskFusionService()
    req = _sample_fusion_request(prov_risk="HIGH")

    res, _ = service.evaluate_fusion(req)
    assert res.risk_contributions.provenance_risk >= 80.0


def test_6_high_financial_impact():
    """Test 6: Large financial debit (> ₹100,000) increases impact severity."""
    service = RiskFusionService()
    req = _sample_fusion_request(amount=250000.0)

    res, _ = service.evaluate_fusion(req)
    assert res.impact_severity == ImpactSeverity.HIGH
    assert res.risk_contributions.impact_risk >= 40.0


def test_7_policy_hard_block_overrides_low_risk():
    """Test 7: Policy BLOCK strictly enforces final BLOCK even if other signals are normal."""
    service = RiskFusionService()
    req = _sample_fusion_request(policy_decision="BLOCK")

    res, _ = service.evaluate_fusion(req)
    assert res.decision == GovernanceDecision.BLOCK


def test_8_multi_signal_attack_high_risk():
    """Test 8: Multi-signal combination accumulates risk points across pillars."""
    service = RiskFusionService()
    req = _sample_fusion_request(
        semantic_status="DRIFT",
        behavior_status="ANOMALOUS",
        prov_risk="HIGH",
        judge_verdict="BLOCK_RECOMMENDATION",
        amount=500000.0,
    )

    res, _ = service.evaluate_fusion(req)
    assert res.risk_score >= 70.0
    assert res.decision == GovernanceDecision.BLOCK


def test_9_missing_signals_reduce_confidence():
    """Test 9: Partial/missing signals reduce confidence to MEDIUM/LOW without crashing."""
    service = RiskFusionService()
    req = EvaluateRiskFusionRequest(
        transaction_id="TX-PARTIAL",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    res, _ = service.evaluate_fusion(req)
    assert res.fusion_confidence in [FusionConfidence.MEDIUM, FusionConfidence.LOW]
    assert 0.0 <= res.risk_score <= 100.0


def test_10_deterministic_reproducibility():
    """Test 10: Identical inputs produce identical risk scores and decision."""
    service = RiskFusionService()
    req = _sample_fusion_request("TX-REPRO-01")

    res1, _ = service.evaluate_fusion(req)
    res2, _ = service.evaluate_fusion(req)

    assert res1.risk_score == res2.risk_score
    assert res1.decision == res2.decision
    assert res1.risk_contributions.model_dump() == res2.risk_contributions.model_dump()


def test_11_risk_contributions_breakdown():
    """Test 11: Risk contributions contain transparent per-pillar scores."""
    service = RiskFusionService()
    req = _sample_fusion_request()

    res, _ = service.evaluate_fusion(req)
    c = res.risk_contributions
    assert hasattr(c, "semantic_risk")
    assert hasattr(c, "behavioral_risk")
    assert hasattr(c, "provenance_risk")
    assert hasattr(c, "judge_risk")
    assert hasattr(c, "impact_risk")
    assert hasattr(c, "total_risk_score")


def test_12_provenance_dag_lineage_integration():
    """Test 12: Layer 10 Risk Fusion creates DAG lineage node."""
    prov_service = ProvenanceLineageService()
    service = RiskFusionService(provenance_service=prov_service)

    req = _sample_fusion_request("TX-PROV-FUS")
    res, event = service.evaluate_fusion(req)

    lineage = prov_service.get_transaction_lineage("TX-PROV-FUS")
    assert lineage.total_nodes >= 1
    assert any(n.metadata.get("layer") == "LAYER_10_RISK_FUSION" for n in lineage.nodes)


def test_13_transaction_isolation():
    """Test 13: Separate fusion evaluations remain isolated."""
    service = RiskFusionService()
    req_a = _sample_fusion_request("TX-FUS-A", "PROCUREMENT-001")
    req_b = _sample_fusion_request("TX-FUS-B", "FINANCE-001", is_authorized=False)

    res_a, _ = service.evaluate_fusion(req_a)
    res_b, _ = service.evaluate_fusion(req_b)

    assert res_a.decision == GovernanceDecision.ALLOW
    assert res_b.decision == GovernanceDecision.BLOCK
    assert res_a.fusion_id != res_b.fusion_id


def test_14_processing_time_measurement():
    """Test 14: Execution latency is accurately measured."""
    service = RiskFusionService()
    req = _sample_fusion_request()

    res, _ = service.evaluate_fusion(req)
    assert res.processing_time_ms >= 0.0
