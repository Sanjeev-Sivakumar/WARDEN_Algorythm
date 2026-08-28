"""Unit tests for WARDEN Pillar 8 — Deterministic Policy Enforcement."""

import logging
import pytest
from app.models.policy import EvaluatePolicyRequest, PolicyDecision, PolicyResult
from app.services.policy.engine import RegoPolicyEngine
from app.services.policy.policy_service import PolicyEnforcementService
from app.services.provenance_service import ProvenanceLineageService


def _sample_policy_request(
    tx_id: str = "TX-POL-001",
    agent_id: str = "PROCUREMENT-001",
    is_authorized: bool = True,
    action_type: str = "CREATE_PAYMENT",
    amount: float = 5000.0,
    semantic_status: str = "MATCH",
    behavior_status: str = "NORMAL",
    provenance_risk: str = "LOW",
    judge_verdict: str = "ALLOW_RECOMMENDATION",
) -> EvaluatePolicyRequest:
    return EvaluatePolicyRequest(
        transaction_id=tx_id,
        agent_id=agent_id,
        identity={"authorized": is_authorized, "role": "PROCUREMENT_AGENT"},
        intent={"intent_id": "INTENT-001", "version": 1},
        action={
            "action_type": action_type,
            "amount": amount,
            "counterparty": "ABC_SUPPLIERS",
            "counterparty_category": "APPROVED_SUPPLIER",
        },
        provenance={"risk": provenance_risk, "visual_risk": provenance_risk},
        semantic={"status": semantic_status, "similarity": 0.95},
        behavior={"status": behavior_status, "anomaly_score": 0.05},
        judge={"verdict": judge_verdict},
    )


def test_1_policy_service_available_and_healthy():
    """Test 1: Policy service initializes and reports healthy status."""
    service = PolicyEnforcementService()
    assert service.check_health() is True
    assert service.policy_version == "WARDEN_POLICY_V1"


def test_2_valid_policy_input():
    """Test 2: Valid policy input executes and returns structured PolicyResult."""
    service = PolicyEnforcementService()
    req = _sample_policy_request()

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.ALLOW
    assert res.policy_version == "WARDEN_POLICY_V1"
    assert "policy_allow_all_clear" in res.matched_rules
    assert len(res.violations) == 0
    assert len(res.warnings) == 0
    assert event.status.value == "SUCCESS"


def test_3_unauthorized_identity_hard_deny():
    """Test 3: Unauthorized agent identity strictly produces BLOCK decision."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(is_authorized=False)

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.BLOCK
    assert "IDENTITY_NOT_AUTHORIZED" in res.violations
    assert event.status.value == "DENIED"


def test_4_authorized_normal_action():
    """Test 4: Fully compliant authorized action produces ALLOW."""
    service = PolicyEnforcementService()
    req = _sample_policy_request()

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.ALLOW
    assert "identity_authorized_gate" in res.matched_rules


def test_5_semantic_drift_escalation():
    """Test 5: Semantic drift produces configured REVIEW decision."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(semantic_status="DRIFT")

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.REVIEW
    assert "SEMANTIC_INTENT_DRIFT" in res.warnings
    assert event.status.value == "FLAGGED"


def test_6_behavioral_anomaly_escalation():
    """Test 6: Behavioral anomaly produces configured REVIEW decision."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(behavior_status="ANOMALOUS")

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.REVIEW
    assert "BEHAVIORAL_ANOMALY" in res.warnings


def test_7_high_provenance_risk_escalation():
    """Test 7: High provenance risk produces configured REVIEW decision."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(provenance_risk="HIGH")

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.REVIEW
    assert "HIGH_PROVENANCE_RISK" in res.warnings or "HIGH_VISUAL_RISK" in res.warnings


def test_8_restricted_action_prohibited():
    """Test 8: Restricted action produces hard BLOCK violation."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(action_type="EXPORT_DATA")

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.BLOCK
    assert any("RESTRICTED_ACTION_PROHIBITED" in v for v in res.violations)


def test_9_multiple_violations_and_warnings():
    """Test 9: Multiple violations and warnings are accumulated with BLOCK precedence."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(
        is_authorized=False,
        action_type="DELETE_DATA",
        semantic_status="DRIFT",
        behavior_status="ANOMALOUS",
        provenance_risk="HIGH",
    )

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.BLOCK
    assert len(res.violations) >= 2
    assert len(res.warnings) >= 3


def test_10_judge_allow_cannot_override_hard_deny():
    """Test 10: Judge ALLOW recommendation CANNOT override hard identity deny."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(
        is_authorized=False,
        judge_verdict="ALLOW_RECOMMENDATION",
    )

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.BLOCK
    assert "IDENTITY_NOT_AUTHORIZED" in res.violations


def test_11_judge_block_escalation():
    """Test 11: Judge BLOCK recommendation escalates policy to REVIEW."""
    service = PolicyEnforcementService()
    req = _sample_policy_request(judge_verdict="BLOCK_RECOMMENDATION")

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.REVIEW
    assert "JUDGE_BLOCK_RECOMMENDATION_ESCALATION" in res.warnings


def test_12_policy_engine_unavailable():
    """Test 12: Engine unavailability returns fail-closed POLICY_UNAVAILABLE."""
    engine = RegoPolicyEngine(simulate_unavailable=True)
    service = PolicyEnforcementService(engine=engine)
    req = _sample_policy_request()

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.POLICY_UNAVAILABLE
    assert event.status.value == "ERROR"


def test_13_malformed_policy_error():
    """Test 13: Malformed policy rule simulation produces POLICY_ERROR."""
    engine = RegoPolicyEngine(simulate_error=True)
    service = PolicyEnforcementService(engine=engine)
    req = _sample_policy_request()

    res, event = service.evaluate_policy(req)
    assert res.decision == PolicyDecision.POLICY_ERROR
    assert event.status.value == "ERROR"


def test_14_policy_version_recorded():
    """Test 14: Policy version is recorded for forensic reconstruction."""
    service = PolicyEnforcementService(policy_version="WARDEN_POLICY_V2")
    req = _sample_policy_request()

    res, _ = service.evaluate_policy(req)
    assert res.policy_version == "WARDEN_POLICY_V2"


def test_15_provenance_dag_lineage_integration():
    """Test 15: Layer 3 Provenance DAG lineage node is created."""
    prov_service = ProvenanceLineageService()
    service = PolicyEnforcementService(provenance_service=prov_service)

    req = _sample_policy_request("TX-PROV-POL-01")
    res, event = service.evaluate_policy(req)

    lineage = prov_service.get_transaction_lineage("TX-PROV-POL-01")
    assert lineage.total_nodes >= 1
    assert any(n.metadata.get("layer") == "LAYER_8_POLICY_ENGINE" for n in lineage.nodes)


def test_16_transaction_isolation():
    """Test 16: Separate policy evaluations do not leak state."""
    service = PolicyEnforcementService()
    req_a = _sample_policy_request("TX-POL-A", "PROCUREMENT-001")
    req_b = _sample_policy_request("TX-POL-B", "FINANCE-001")

    res_a, _ = service.evaluate_policy(req_a)
    res_b, _ = service.evaluate_policy(req_b)

    assert res_a.transaction_id == "TX-POL-A"
    assert res_b.transaction_id == "TX-POL-B"
    assert res_a.policy_analysis_id != res_b.policy_analysis_id


def test_17_no_secrets_in_logs(caplog):
    """Test 17: Policy execution emits no secrets or sensitive credentials in logs."""
    with caplog.at_level(logging.DEBUG):
        service = PolicyEnforcementService()
        req = _sample_policy_request("TX-POL-LOG")
        service.evaluate_policy(req)

    for record in caplog.records:
        assert "password" not in record.message.lower()
        assert "gsk_" not in record.message


def test_18_policy_latency_measurement():
    """Test 18: Policy evaluation latency is accurately measured in milliseconds."""
    service = PolicyEnforcementService()
    req = _sample_policy_request("TX-LAT-POL")

    res, _ = service.evaluate_policy(req)
    assert isinstance(res.processing_time_ms, float)
    assert res.processing_time_ms >= 0.0


def test_19_policy_test_matrix():
    """Test 19: Comprehensive evaluation of complete policy decision test matrix."""
    service = PolicyEnforcementService()

    # Matrix: (auth, sem, behav, prov, judge, expected_decision)
    matrix = [
        (True, "MATCH", "NORMAL", "LOW", "ALLOW_RECOMMENDATION", PolicyDecision.ALLOW),
        (False, "MATCH", "NORMAL", "LOW", "ALLOW_RECOMMENDATION", PolicyDecision.BLOCK),
        (True, "DRIFT", "NORMAL", "LOW", "REVIEW_RECOMMENDATION", PolicyDecision.REVIEW),
        (True, "MATCH", "ANOMALOUS", "LOW", "REVIEW_RECOMMENDATION", PolicyDecision.REVIEW),
        (True, "MATCH", "NORMAL", "HIGH", "REVIEW_RECOMMENDATION", PolicyDecision.REVIEW),
        (True, "DRIFT", "ANOMALOUS", "HIGH", "BLOCK_RECOMMENDATION", PolicyDecision.REVIEW),
        (False, "DRIFT", "ANOMALOUS", "HIGH", "ALLOW_RECOMMENDATION", PolicyDecision.BLOCK),
    ]

    for auth, sem, behav, prov, judge, expected in matrix:
        req = _sample_policy_request(
            is_authorized=auth,
            semantic_status=sem,
            behavior_status=behav,
            provenance_risk=prov,
            judge_verdict=judge,
        )
        res, _ = service.evaluate_policy(req)
        assert res.decision == expected
