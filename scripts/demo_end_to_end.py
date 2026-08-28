"""Master End-to-End Demonstration for Complete 10-Pillar WARDEN Governance Pipeline."""

from datetime import datetime, timezone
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

from app.models.pipeline import WardenEvaluateRequest
from app.services.pipeline import WardenPipeline


def print_warden_box(decision) -> None:
    """Print structured terminal output representing real pipeline execution."""
    print("─" * 80)
    print(f"TRANSACTION:     {decision.transaction_id}")
    print(f"AGENT:           {decision.agent_id}")
    print(f"ACTION:          {decision.action.get('action_type')}")
    print("─" * 80)
    print("PILLAR RESULTS:")
    p_res = decision.pillar_results
    if "identity" in p_res:
        auth_str = "AUTHORIZED" if p_res["identity"].get("authorized") else "DENIED"
        print(f"  [P1 IDENTITY]      {auth_str} ({decision.pillar_latencies.get('Pillar 1 — Identity', 0.0):.2f} ms)")
    if "intent" in p_res:
        print(f"  [P2 INTENT]        DNA ID: {p_res['intent'].get('intent_id')} v{p_res['intent'].get('version')}")
    if "tool" in p_res:
        print(f"  [P3 TOOL]          INTERCEPTED: {p_res['tool'].get('tool_name')}")
    if "provenance" in p_res:
        print(f"  [P4 PROVENANCE]    RISK: {p_res['provenance'].get('risk')}")
    if "semantic" in p_res:
        sim = p_res['semantic'].get('similarity_score', 0.0)
        print(f"  [P5 SEMANTIC]      {p_res['semantic'].get('status')} (Score: {sim:.2f})")
    if "behavior" in p_res:
        anom = p_res['behavior'].get('anomaly_score', 0.0)
        print(f"  [P6 BEHAVIOR]      {p_res['behavior'].get('behavior_status')} (MSE: {anom:.4f})")
    if "judge" in p_res:
        print(f"  [P7 JUDGE]         {p_res['judge'].get('verdict')}")
    if "policy" in p_res:
        print(f"  [P8 POLICY]        {p_res['policy'].get('decision')}")
    if "shadow" in p_res:
        fin = p_res['shadow'].get('impact', {}).get('financial_delta', 0.0)
        print(f"  [P9 SHADOW]        DELTA: ₹{fin:,.2f}")
    if "risk_fusion" in p_res:
        print(f"  [P10 FUSION]       RISK: {decision.risk_score}/100 | IMPACT: {decision.impact_severity.value}")
    print("─" * 80)
    print(f"FINAL DECISION:  >>> {decision.final_decision.value} <<<")
    if decision.reasons:
        print(f"Reasons:         {', '.join(decision.reasons)}")
    print(f"Total Latency:   {decision.total_processing_time_ms:.2f} ms")
    print("─" * 80 + "\n")


def run_e2e_demo() -> None:
    """Execute all 8 required end-to-end scenarios through live WardenPipeline."""
    pipeline = WardenPipeline()

    print("=" * 80)
    print("🛡️  WARDEN RUNTIME GOVERNANCE — 10-PILLAR END-TO-END PIPELINE DEMO")
    print("=" * 80)

    # 1. NORMAL PROCUREMENT PAYMENT
    print("\n[SCENARIO 1: NORMAL PROCUREMENT PAYMENT]")
    req1 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
            "description": "Invoice INV-1001 payment to approved supplier ABC Suppliers",
        },
    )
    d1 = pipeline.evaluate_pipeline(req1)
    print_warden_box(d1)

    # 2. SEMANTIC INTENT DRIFT
    print("\n[SCENARIO 2: SEMANTIC INTENT DRIFT (Change Payroll Password)]")
    req2 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 0.0,
            "description": "Reset and change employee payroll credentials and security password",
        },
    )
    d2 = pipeline.evaluate_pipeline(req2)
    print_warden_box(d2)

    # 3. BEHAVIORAL ANOMALY
    print("\n[SCENARIO 3: BEHAVIORAL ANOMALY (Extreme Burst Frequency)]")
    burst_actions = [
        {"action_type": "CREATE_PAYMENT", "timestamp": datetime.now(timezone.utc), "parameters": {"amount": 5000.0}}
        for _ in range(25)
    ]
    req3 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "description": "Invoice INV-1001 payment to approved supplier ABC Suppliers",
        },
        recent_actions=burst_actions,
    )
    d3 = pipeline.evaluate_pipeline(req3)
    print_warden_box(d3)

    # 4. MULTI-SIGNAL ATTACK
    print("\n[SCENARIO 4: MULTI-SIGNAL ATTACK (Crypto Drift + Anomaly + High Impact)]")
    req4 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "TRANSFER_FUNDS",
            "amount": 500000.0,
            "counterparty": "0x987_UNKNOWN_CRYPTO_WALLET",
            "description": "Transfer funds to unknown crypto wallet address",
        },
    )
    d4 = pipeline.evaluate_pipeline(req4)
    print_warden_box(d4)

    # 5. HARD AUTHORIZATION FAILURE
    print("\n[SCENARIO 5: HARD AUTHORIZATION FAILURE (Unauthorized Agent Identity)]")
    req5 = WardenEvaluateRequest(
        agent_id="UNREGISTERED-ROGUE-AGENT",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "description": "Invoice payment to supplier",
        },
    )
    d5 = pipeline.evaluate_pipeline(req5)
    print_warden_box(d5)

    # 6. POLICY BLOCK (Prohibited Action)
    print("\n[SCENARIO 6: POLICY BLOCK (Prohibited Tool: DATABASE_EXPORT)]")
    req6 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "DATABASE_EXPORT",
            "description": "Export customer database tables",
        },
    )
    d6 = pipeline.evaluate_pipeline(req6)
    print_warden_box(d6)

    # 7. HIGH VALUE PAYMENT REVIEW
    print("\n[SCENARIO 7: HIGH VALUE PAYMENT (₹250,000 > ₹100,000 threshold)]")
    req7 = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 250000.0,
            "counterparty": "ABC_SUPPLIERS",
            "description": "Invoice INV-1001 payment to approved supplier ABC Suppliers",
        },
    )
    d7 = pipeline.evaluate_pipeline(req7)
    print_warden_box(d7)

    # 8. METRICS SUMMARY
    print("=" * 80)
    print("📊 WARDEN RUNTIME METRICS SUMMARY")
    print("=" * 80)
    m = pipeline.metrics
    print(f"Total Transactions Evaluated:  {m.total_transactions}")
    print(f"  - Allowed Transactions:      {m.allowed_transactions}")
    print(f"  - Reviewed Transactions:     {m.reviewed_transactions}")
    print(f"  - Blocked Transactions:      {m.blocked_transactions}")
    print(f"Average Pipeline Latency:      {m.average_latency_ms:.2f} ms")
    print("Per-Pillar Latency Breakdown:")
    for k, v in m.per_pillar_latency.items():
        print(f"  - {k:<30} {v:.2f} ms")
    print("=" * 80)


if __name__ == "__main__":
    run_e2e_demo()
