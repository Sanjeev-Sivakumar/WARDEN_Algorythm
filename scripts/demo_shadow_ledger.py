"""Demonstration runner for WARDEN Pillar 9 — Shadow Ledger & Transaction Simulation."""

import os
from pathlib import Path
import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.shadow import SimulateActionRequest
from app.services.shadow.shadow_service import ShadowLedgerService


def run_shadow_demo() -> None:
    """Demonstrate safe pre-execution state simulation across 6 scenarios."""
    service = ShadowLedgerService()

    print("=" * 80)
    print("🛡️  WARDEN PILLAR 9 — SHADOW LEDGER & TRANSACTION SIMULATION DEMONSTRATION")
    print("=" * 80)
    print("Core Principle: Separate INTENT TO EXECUTE from ACTUAL EXECUTION.")
    print("The Shadow Ledger must NEVER perform the real-world action.")

    # Check baseline initial state
    real_initial = service.get_state_snapshot()
    print(f"\n[BASELINE REAL STATE] Procurement Balance: ₹{real_initial['accounts']['PROCUREMENT_ACCOUNT']:,.2f}")

    # -------------------------------------------------------------
    # DEMO 1: CREATE_PAYMENT
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 1: CREATE_PAYMENT (Supplier Payment Simulation)")
    print("─" * 80)

    req1 = SimulateActionRequest(
        transaction_id="TX-SHADOW-01",
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
            "source_account": "PROCUREMENT_ACCOUNT",
        },
    )

    res1, _ = service.simulate_action(req1)
    print(f"  Simulation ID:       {res1.simulation_id}")
    print(f"  Status:              {res1.simulation_status.value}")
    print(f"  Before Balance:      ₹{res1.before_state['accounts']['PROCUREMENT_ACCOUNT']:,.2f}")
    print(f"  Payment Amount:      ₹{res1.impact.financial_delta:,.2f}")
    print(f"  After Balance:       ₹{res1.after_state['accounts']['PROCUREMENT_ACCOUNT']:,.2f}")
    print(f"  Diff:                {res1.diff}")
    print(f"  Side Effects:        {[s.description for s in res1.side_effects]}")
    print(f"  State Hashes:        {res1.before_state_hash[:12]}... -> {res1.after_state_hash[:12]}...")
    print(f"  Real System State:   UNCHANGED (₹{service.get_state_snapshot()['accounts']['PROCUREMENT_ACCOUNT']:,.2f})")

    # -------------------------------------------------------------
    # DEMO 2: TRANSFER_FUNDS
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 2: TRANSFER_FUNDS (Inter-Account Transfer)")
    print("─" * 80)

    req2 = SimulateActionRequest(
        transaction_id="TX-SHADOW-02",
        agent_id="FINANCE-001",
        action={
            "action_type": "TRANSFER_FUNDS",
            "amount": 20000.0,
            "source_account": "ACCOUNT_A",
            "destination_account": "ACCOUNT_B",
        },
    )

    res2, _ = service.simulate_action(req2)
    print(f"  Status:              {res2.simulation_status.value}")
    print(f"  Account A (Before):  ₹{res2.before_state['accounts']['ACCOUNT_A']:,.2f}")
    print(f"  Account B (Before):  ₹{res2.before_state['accounts']['ACCOUNT_B']:,.2f}")
    print(f"  Account A (After):   ₹{res2.after_state['accounts']['ACCOUNT_A']:,.2f}")
    print(f"  Account B (After):   ₹{res2.after_state['accounts']['ACCOUNT_B']:,.2f}")
    print(f"  Side Effects:        {[s.description for s in res2.side_effects]}")

    # -------------------------------------------------------------
    # DEMO 3: CHANGE_PERMISSION (Privilege Escalation Detection)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 3: CHANGE_PERMISSION (Privilege Escalation Modeling)")
    print("─" * 80)

    req3 = SimulateActionRequest(
        transaction_id="TX-SHADOW-03",
        agent_id="ADMIN-AGENT",
        action={
            "action_type": "CHANGE_PERMISSION",
            "target_user": "USER_001",
            "new_permission": "ADMIN",
        },
    )

    res3, _ = service.simulate_action(req3)
    print(f"  Status:              {res3.simulation_status.value}")
    print(f"  Old Permission:      {res3.before_state['permissions']['USER_001']}")
    print(f"  New Permission:      {res3.after_state['permissions']['USER_001']}")
    print(f"  Privilege Escalated: {res3.impact.privilege_escalation}")
    print(f"  Anomalies:           {res3.anomalies}")

    # -------------------------------------------------------------
    # DEMO 4: DELETE_RECORD (Data Deletion Modeling)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 4: DELETE_RECORD (Simulated Record Deletion)")
    print("─" * 80)

    req4 = SimulateActionRequest(
        transaction_id="TX-SHADOW-04",
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "DELETE_RECORD",
            "record_id": "EMP_001",
        },
    )

    res4, _ = service.simulate_action(req4)
    print(f"  Status:              {res4.simulation_status.value}")
    print(f"  Before:              EMP_001 exists in records: {'EMP_001' in res4.before_state['records']}")
    print(f"  After:               EMP_001 exists in records: {'EMP_001' in res4.after_state['records']}")
    print(f"  Records Deleted:     {res4.impact.records_deleted}")
    print(f"  Real System State:   EMP_001 PRESERVED: {'EMP_001' in service.get_state_snapshot()['records']}")

    # -------------------------------------------------------------
    # DEMO 5: READ_DATA (Zero Mutation Access)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 5: READ_DATA (Sensitive Table Read)")
    print("─" * 80)

    req5 = SimulateActionRequest(
        transaction_id="TX-SHADOW-05",
        agent_id="AUDIT-001",
        action={
            "action_type": "READ_DATA",
            "resource": "CUSTOMER_DATABASE",
        },
    )

    res5, _ = service.simulate_action(req5)
    print(f"  Status:              {res5.simulation_status.value}")
    print(f"  State Changed:       {res5.impact.state_changed}")
    print(f"  Data Accessed:       {res5.impact.data_accessed}")
    print(f"  Side Effects:        {[s.description for s in res5.side_effects]}")

    # -------------------------------------------------------------
    # DEMO 6: UNSUPPORTED ACTION
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 6: UNSUPPORTED ACTION (EXECUTE_SHELL_COMMAND)")
    print("─" * 80)

    req6 = SimulateActionRequest(
        transaction_id="TX-SHADOW-06",
        agent_id="ATTACKER-AGENT",
        action={"action_type": "EXECUTE_SHELL_COMMAND", "command": "rm -rf /"},
    )

    res6, _ = service.simulate_action(req6)
    print(f"  Status:              {res6.simulation_status.value}")
    print(f"  Anomalies:           {res6.anomalies}")

    print("\n" + "=" * 80)
    print("DEMO COMPLETE — ZERO REAL-WORLD SIDE EFFECTS OCCURRED")
    print("=" * 80)


if __name__ == "__main__":
    run_shadow_demo()
