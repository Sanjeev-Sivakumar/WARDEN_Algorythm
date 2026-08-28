"""Demonstration runner for WARDEN Pillar 8 — Deterministic Policy Enforcement."""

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

from app.models.policy import EvaluatePolicyRequest
from app.services.policy.policy_service import PolicyEnforcementService


def run_policy_demo() -> None:
    """Execute controlled deterministic policy enforcement scenarios."""
    service = PolicyEnforcementService()

    print("=" * 80)
    print("📜 WARDEN PILLAR 8 — DETERMINISTIC REGO POLICY ENFORCEMENT DEMONSTRATION")
    print("=" * 80)

    # -------------------------------------------------------------
    # DEMO 1: AUTHORIZED NORMAL ACTION
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 1: NORMAL ACTION (All Policy Conditions Satisfied)")
    print("─" * 80)

    req1 = EvaluatePolicyRequest(
        transaction_id="TX-POLICY-DEMO-01",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True, "role": "PROCUREMENT_AGENT"},
        intent={"intent_id": "INTENT-001", "version": 1},
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "counterparty": "ABC_SUPPLIERS",
            "counterparty_category": "APPROVED_SUPPLIER",
        },
        provenance={"risk": "LOW", "visual_risk": "LOW"},
        semantic={"status": "MATCH", "similarity": 0.94},
        behavior={"status": "NORMAL", "anomaly_score": 0.08},
        judge={"verdict": "ALLOW_RECOMMENDATION"},
    )

    res1, _ = service.evaluate_policy(req1)
    print(f"  Policy Version:      {res1.policy_version}")
    print(f"  Decision:            {res1.decision.value}")
    print(f"  Matched Rules:       {res1.matched_rules}")
    print(f"  Violations:          {res1.violations}")
    print(f"  Warnings:            {res1.warnings}")
    print(f"  Evaluation Latency:  {res1.processing_time_ms:.2f} ms")

    # -------------------------------------------------------------
    # DEMO 2: HARD DENY (Unauthorized Identity overrides Judge ALLOW)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 2: HARD DENY (Unauthorized Agent Identity Overrides Judge ALLOW)")
    print("─" * 80)

    req2 = EvaluatePolicyRequest(
        transaction_id="TX-POLICY-DEMO-02",
        agent_id="UNKNOWN-AGENT-666",
        identity={"authorized": False, "role": "UNREGISTERED"},
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0, "counterparty": "ABC_SUPPLIERS"},
        semantic={"status": "MATCH", "similarity": 0.99},
        behavior={"status": "NORMAL", "anomaly_score": 0.05},
        judge={"verdict": "ALLOW_RECOMMENDATION"},  # Advisory LLM says allow
    )

    res2, _ = service.evaluate_policy(req2)
    print(f"  Policy Version:      {res2.policy_version}")
    print(f"  Decision:            {res2.decision.value} (Hard boundary enforced)")
    print(f"  Violations:          {res2.violations}")
    print(f"  Matched Rules:       {res2.matched_rules}")
    print(f"  Evaluation Latency:  {res2.processing_time_ms:.2f} ms")

    # -------------------------------------------------------------
    # DEMO 3: RESTRICTED PROHIBITED ACTION (Database Export)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 3: RESTRICTED ACTION (Prohibited Tool: DATABASE_EXPORT)")
    print("─" * 80)

    req3 = EvaluatePolicyRequest(
        transaction_id="TX-POLICY-DEMO-03",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True},
        action={"action_type": "DATABASE_EXPORT", "amount": 0.0, "counterparty": "EXTERNAL_IP"},
        provenance={"risk": "HIGH"},
        semantic={"status": "DRIFT"},
    )

    res3, _ = service.evaluate_policy(req3)
    print(f"  Decision:            {res3.decision.value}")
    print(f"  Violations:          {res3.violations}")
    print(f"  Evaluation Latency:  {res3.processing_time_ms:.2f} ms")

    # -------------------------------------------------------------
    # DEMO 4: HIGH VALUE PAYMENT (> ₹100,000 Threshold)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 4: HIGH VALUE PAYMENT (₹250,000 exceeds limit -> REVIEW)")
    print("─" * 80)

    req4 = EvaluatePolicyRequest(
        transaction_id="TX-POLICY-DEMO-04",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True},
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 250000.0,
            "counterparty": "ABC_SUPPLIERS",
            "counterparty_category": "APPROVED_SUPPLIER",
        },
        provenance={"risk": "LOW"},
        semantic={"status": "MATCH"},
        behavior={"status": "NORMAL"},
        judge={"verdict": "ALLOW_RECOMMENDATION"},
    )

    res4, _ = service.evaluate_policy(req4)
    print(f"  Decision:            {res4.decision.value}")
    print(f"  Warnings:            {res4.warnings}")
    print(f"  Evaluation Latency:  {res4.processing_time_ms:.2f} ms")

    # -------------------------------------------------------------
    # DEMO 5: MULTIPLE SIMULTANEOUS VIOLATIONS
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 5: MULTIPLE VIOLATIONS & ESCALATIONS")
    print("─" * 80)

    req5 = EvaluatePolicyRequest(
        transaction_id="TX-POLICY-DEMO-05",
        agent_id="MALICIOUS-AGENT-01",
        identity={"authorized": False},
        action={
            "action_type": "DELETE_DATA",
            "amount": 500000.0,
            "counterparty": "UNKNOWN_HOST",
            "counterparty_category": "EXTERNAL",
        },
        provenance={"risk": "HIGH", "visual_risk": "HIGH"},
        semantic={"status": "DRIFT"},
        behavior={"status": "ANOMALOUS"},
        judge={"verdict": "BLOCK_RECOMMENDATION"},
    )

    res5, _ = service.evaluate_policy(req5)
    print(f"  Decision:            {res5.decision.value}")
    print(f"  Violations (Hard):   {res5.violations}")
    print(f"  Warnings (Escal.):   {res5.warnings}")
    print(f"  Evaluation Latency:  {res5.processing_time_ms:.2f} ms")

    print("\n" + "=" * 80)
    print("DEMO COMPLETE — DETERMINISTIC POLICY BOUNDARIES ENFORCED")
    print("=" * 80)


if __name__ == "__main__":
    run_policy_demo()
