"""Unit tests for WARDEN Pillar 9 — Shadow Ledger & Transaction Simulation."""

import pytest
from app.models.shadow import (
    SideEffectType,
    SimulateActionRequest,
    SimulationStatus,
)
from app.services.provenance_service import ProvenanceLineageService
from app.services.shadow.diff import compute_state_diff, hash_state
from app.services.shadow.shadow_service import ShadowLedgerService
from app.services.shadow.state_store import InMemoryShadowStateStore


def test_1_isolated_shadow_state_creation():
    """Test 1: Create isolated shadow copy detached from real state."""
    store = InMemoryShadowStateStore()
    real_initial = store.get_real_state()
    shadow = store.create_shadow_copy()

    shadow["accounts"]["PROCUREMENT_ACCOUNT"] = 0.0
    assert store.get_real_state()["accounts"]["PROCUREMENT_ACCOUNT"] == real_initial["accounts"]["PROCUREMENT_ACCOUNT"]


def test_2_create_payment_simulation():
    """Test 2: CREATE_PAYMENT simulation debits balance and creates payment record."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-01",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0, "invoice": "INV-1001"},
    )

    res, event = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.impact.financial_delta == -5000.0
    assert res.after_state["accounts"]["PROCUREMENT_ACCOUNT"] == 495000.0
    assert "PAY-INV-1001" in res.after_state["payments"]
    assert event.status.value == "SUCCESS"


def test_3_transfer_funds_simulation():
    """Test 3: TRANSFER_FUNDS simulation debits source and credits destination."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-02",
        agent_id="FINANCE-001",
        action={"action_type": "TRANSFER_FUNDS", "amount": 20000.0, "source_account": "ACCOUNT_A", "destination_account": "ACCOUNT_B"},
    )

    res, _ = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.after_state["accounts"]["ACCOUNT_A"] == 80000.0
    assert res.after_state["accounts"]["ACCOUNT_B"] == 70000.0


def test_4_update_record_simulation():
    """Test 4: UPDATE_RECORD simulation computes field changes."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-03",
        agent_id="HR-AGENT",
        action={"action_type": "UPDATE_RECORD", "record_id": "EMP_001", "parameters": {"fields": {"status": "inactive"}}},
    )

    res, _ = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.impact.records_modified == 1
    assert res.after_state["records"]["EMP_001"]["status"] == "inactive"


def test_5_delete_record_simulation():
    """Test 5: DELETE_RECORD simulation removes record in shadow state only."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-04",
        agent_id="HR-AGENT",
        action={"action_type": "DELETE_RECORD", "record_id": "EMP_001"},
    )

    res, _ = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.impact.records_deleted == 1
    assert "EMP_001" not in res.after_state["records"]
    assert "EMP_001" in service.get_state_snapshot()["records"]


def test_6_change_permission_privilege_escalation():
    """Test 6: CHANGE_PERMISSION detects privilege escalation."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-05",
        agent_id="ADMIN-AGENT",
        action={"action_type": "CHANGE_PERMISSION", "target_user": "USER_001", "new_permission": "ADMIN"},
    )

    res, _ = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.impact.privilege_escalation is True
    assert any(s.type == SideEffectType.PRIVILEGE_ESCALATION for s in res.side_effects)


def test_7_read_data_simulation():
    """Test 7: READ_DATA produces zero state mutation with data accessed flag."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-06",
        agent_id="AUDIT-001",
        action={"action_type": "READ_DATA", "resource": "CUSTOMER_DATABASE"},
    )

    res, _ = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.SIMULATED
    assert res.impact.state_changed is False
    assert res.impact.data_accessed is True
    assert res.impact.financial_delta == 0.0


def test_8_unsupported_action():
    """Test 8: Dangerous/unsupported actions produce UNSUPPORTED_ACTION status."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-07",
        agent_id="ATTACKER-AGENT",
        action={"action_type": "EXECUTE_SHELL_COMMAND", "command": "rm -rf /"},
    )

    res, event = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.UNSUPPORTED_ACTION
    assert event.status.value == "FLAGGED"


def test_9_invalid_action_parameters():
    """Test 9: Invalid parameters (negative payment) produce INVALID_ACTION status."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-SHAD-08",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": -500.0},
    )

    res, event = service.simulate_action(req)
    assert res.simulation_status == SimulationStatus.INVALID_ACTION
    assert event.status.value == "ERROR"


def test_10_original_state_immutability():
    """Test 10: Verify real baseline state remains completely immutable after simulation."""
    service = ShadowLedgerService()
    initial_balance = service.get_state_snapshot()["accounts"]["PROCUREMENT_ACCOUNT"]

    req = SimulateActionRequest(
        transaction_id="TX-SHAD-09",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 100000.0},
    )
    service.simulate_action(req)

    current_balance = service.get_state_snapshot()["accounts"]["PROCUREMENT_ACCOUNT"]
    assert current_balance == initial_balance


def test_11_transaction_isolation():
    """Test 11: Distinct simulations remain strictly isolated from one another."""
    service = ShadowLedgerService()

    req_a = SimulateActionRequest(
        transaction_id="TX-ISO-01",
        agent_id="AGENT-A",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    req_b = SimulateActionRequest(
        transaction_id="TX-ISO-02",
        agent_id="AGENT-B",
        action={"action_type": "CREATE_PAYMENT", "amount": 10000.0},
    )

    res_a, _ = service.simulate_action(req_a)
    res_b, _ = service.simulate_action(req_b)

    assert res_a.after_state["accounts"]["PROCUREMENT_ACCOUNT"] == 495000.0
    assert res_b.after_state["accounts"]["PROCUREMENT_ACCOUNT"] == 490000.0


def test_12_idempotency():
    """Test 12: Identical actions simulated twice against same initial state produce same result."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-IDEM-01",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    res_1, _ = service.simulate_action(req)
    res_2, _ = service.simulate_action(req)

    assert res_1.after_state["accounts"]["PROCUREMENT_ACCOUNT"] == res_2.after_state["accounts"]["PROCUREMENT_ACCOUNT"]
    assert res_1.after_state_hash == res_2.after_state_hash


def test_13_before_after_diff():
    """Test 13: Accurate delta diff is calculated."""
    before = {"accounts": {"A": 100.0}}
    after = {"accounts": {"A": 80.0}}
    diff = compute_state_diff(before, after)

    assert diff["accounts"]["A"]["delta"] == -20.0
    assert diff["accounts"]["A"]["action"] == "MODIFIED"


def test_14_financial_impact_calculation():
    """Test 14: Quantitative financial impact is accurately recorded."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-FIN-01",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 7500.0},
    )

    res, _ = service.simulate_action(req)
    assert res.impact.financial_delta == -7500.0


def test_15_provenance_dag_lineage_integration():
    """Test 15: Shadow Ledger creates DAG lineage node."""
    prov_service = ProvenanceLineageService()
    service = ShadowLedgerService(provenance_service=prov_service)

    req = SimulateActionRequest(
        transaction_id="TX-PROV-SHAD",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )
    res, event = service.simulate_action(req)

    lineage = prov_service.get_transaction_lineage("TX-PROV-SHAD")
    assert lineage.total_nodes >= 1
    assert any(n.metadata.get("layer") == "LAYER_9_SHADOW_LEDGER" for n in lineage.nodes)


def test_16_state_hashing_consistency():
    """Test 16: Cryptographic SHA-256 state hashing is deterministic."""
    state = {"accounts": {"PROCUREMENT_ACCOUNT": 500000.0}, "records": {"EMP_001": {"role": "viewer"}}}
    h1 = hash_state(state)
    h2 = hash_state(state)
    assert h1 == h2
    assert len(h1) == 64


def test_17_processing_time_measurement():
    """Test 17: Simulation duration is measured and positive."""
    service = ShadowLedgerService()
    req = SimulateActionRequest(
        transaction_id="TX-TIME-01",
        agent_id="PROCUREMENT-001",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
    )

    res, _ = service.simulate_action(req)
    assert res.processing_time_ms >= 0.0
