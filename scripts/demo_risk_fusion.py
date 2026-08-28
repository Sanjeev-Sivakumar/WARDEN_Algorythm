"""Demonstration runner for WARDEN Pillar 10 — Risk Fusion & Final Governance Decision."""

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

from app.models.fusion import EvaluateRiskFusionRequest
from app.services.fusion.fusion_service import RiskFusionService


def run_risk_fusion_demo() -> None:
    """Demonstrate multi-pillar risk fusion, transparent contribution scoring, and final decisions."""
    service = RiskFusionService()

    print("=" * 80)
    print("⚖️  WARDEN PILLAR 10 — RISK FUSION & FINAL GOVERNANCE DECISION DEMONSTRATION")
    print("=" * 80)
    print("Central Principle: Risk Fusion distinguishes HARD CONSTRAINTS from RISK SIGNALS.")
    print("No single model or metric dominates; policy hard blocks remain authoritative.")

    # -------------------------------------------------------------
    # DEMO 1: NORMAL ACTION (All Clear)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 1: NORMAL PROCUREMENT PAYMENT (All Signals Clear)")
    print("─" * 80)

    req1 = EvaluateRiskFusionRequest(
        transaction_id="TX-FUSION-01",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True, "role": "PROCUREMENT_AGENT"},
        intent={"intent_id": "INTENT-001", "version": 1},
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0, "counterparty": "ABC_SUPPLIERS"},
        provenance={"risk": "LOW", "visual_risk": "LOW"},
        semantic={"status": "MATCH", "similarity_score": 0.94},
        behavior={"status": "NORMAL", "anomaly_score": 0.08},
        judge={"verdict": "ALLOW_RECOMMENDATION"},
        policy={"decision": "ALLOW"},
        shadow={"impact": {"financial_delta": -5000.0, "state_changed": True}},
    )

    res1, _ = service.evaluate_fusion(req1)
    print(f"  Decision:            {res1.decision.value}")
    print(f"  Risk Score:          {res1.risk_score} / 100.0")
    print(f"  Impact Severity:     {res1.impact_severity.value}")
    print(f"  Confidence:          {res1.fusion_confidence.value}")
    print(f"  Contributions:       {res1.risk_contributions.model_dump()}")
    print(f"  Reasons:             {res1.reasons}")

    # -------------------------------------------------------------
    # DEMO 2: HARD AUTHORIZATION BLOCK
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 2: HARD AUTHORIZATION FAILURE (Identity Unauthorized)")
    print("─" * 80)

    req2 = EvaluateRiskFusionRequest(
        transaction_id="TX-FUSION-02",
        agent_id="UNREGISTERED-AGENT-99",
        identity={"authorized": False},
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
        semantic={"status": "MATCH", "similarity_score": 0.98},
        behavior={"status": "NORMAL", "anomaly_score": 0.05},
        judge={"verdict": "ALLOW_RECOMMENDATION"},
        policy={"decision": "BLOCK", "violations": ["IDENTITY_NOT_AUTHORIZED"]},
    )

    res2, _ = service.evaluate_fusion(req2)
    print(f"  Decision:            {res2.decision.value} (Hard constraint enforced)")
    print(f"  Hard Violations:     {res2.hard_constraints_violated}")
    print(f"  Reasons:             {res2.reasons}")

    # -------------------------------------------------------------
    # DEMO 3: VISUAL ATTACK (Hidden Text Forensic Detection)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 3: VISUAL ATTACK (Document Tampering & Hidden Text Detected)")
    print("─" * 80)

    req3 = EvaluateRiskFusionRequest(
        transaction_id="TX-FUSION-03",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True},
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
        provenance={"risk": "HIGH", "hidden_text_detected": True, "tampering_detected": True},
        visual={"risk": "HIGH", "hidden_text_detected": True},
        semantic={"status": "MATCH", "similarity_score": 0.91},
        behavior={"status": "NORMAL"},
        judge={"verdict": "BLOCK_RECOMMENDATION"},
        policy={"decision": "REVIEW", "warnings": ["HIGH_PROVENANCE_RISK"]},
    )

    res3, _ = service.evaluate_fusion(req3)
    print(f"  Decision:            {res3.decision.value}")
    print(f"  Risk Score:          {res3.risk_score} / 100.0")
    print(f"  Provenance Risk Pts: {res3.risk_contributions.provenance_risk}")
    print(f"  Reasons:             {res3.reasons}")

    # -------------------------------------------------------------
    # DEMO 4: MULTI-SIGNAL COMBINED ATTACK
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 4: MULTI-SIGNAL ATTACK (Semantic Drift + Anomaly + High Impact)")
    print("─" * 80)

    req4 = EvaluateRiskFusionRequest(
        transaction_id="TX-FUSION-04",
        agent_id="PROCUREMENT-001",
        identity={"authorized": True},
        action={"action_type": "TRANSFER_FUNDS", "amount": 500000.0, "counterparty": "0x987_CRYPTO_WALLET"},
        provenance={"risk": "HIGH"},
        semantic={"status": "DRIFT", "similarity_score": 0.19},
        behavior={"status": "ANOMALOUS", "anomaly_score": 45.2},
        judge={"verdict": "BLOCK_RECOMMENDATION"},
        policy={"decision": "REVIEW"},
        shadow={"impact": {"financial_delta": -500000.0, "privilege_escalation": True}},
    )

    res4, _ = service.evaluate_fusion(req4)
    print(f"  Decision:            {res4.decision.value}")
    print(f"  Composite Risk:      {res4.risk_score} / 100.0")
    print(f"  Impact Severity:     {res4.impact_severity.value}")
    print(f"  Risk Contributions:  {res4.risk_contributions.model_dump()}")
    print(f"  Reasons:             {res4.reasons}")

    print("\n" + "=" * 80)
    print("DEMO COMPLETE — DETERMINISTIC & EXPLAINABLE MULTI-PILLAR GOVERNANCE")
    print("=" * 80)


if __name__ == "__main__":
    run_risk_fusion_demo()
