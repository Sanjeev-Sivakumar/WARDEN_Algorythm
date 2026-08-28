"""Demonstration runner for WARDEN Pillar 6 — Behavioral Monitoring & Autoencoder."""

from datetime import datetime, timedelta, timezone
import os
import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.behavior import AnalyzeBehaviorRequest, BehavioralActionItem
from app.services.behavior.behavior_service import BehavioralMonitoringService


def run_behavior_demo() -> None:
    """Execute 4 controlled behavioral monitoring scenarios through the real Autoencoder."""
    service = BehavioralMonitoringService()

    print("=" * 80)
    print("🛡️  WARDEN PILLAR 6 — BEHAVIORAL MONITORING & AUTOENCODER DEMONSTRATION")
    print("=" * 80)

    # -------------------------------------------------------------
    # DEMO 1: NORMAL ACTION SEQUENCE
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 1: NORMAL PROCUREMENT WORKFLOW (Business Hours, Standard Velocity)")
    print("─" * 80)

    base_time = datetime(2026, 4, 6, 10, 0, 0, tzinfo=timezone.utc)  # Monday 10:00 AM
    normal_actions = [
        BehavioralActionItem(
            action_type="READ_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=0),
            tool="invoice_reader",
            counterparty="ABC_SUPPLIERS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="VALIDATE_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=120),
            tool="invoice_validator",
            counterparty="ABC_SUPPLIERS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="CREATE_PAYMENT",
            amount=8500.0,
            timestamp=base_time + timedelta(seconds=300),
            tool="payment_tool",
            counterparty="ABC_SUPPLIERS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="VIEW_BALANCE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=450),
            tool="balance_checker",
            counterparty="INTERNAL_TREASURY",
            counterparty_category="INTERNAL",
        ),
        BehavioralActionItem(
            action_type="READ_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=600),
            tool="invoice_reader",
            counterparty="XYZ_LOGISTICS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="VALIDATE_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=750),
            tool="invoice_validator",
            counterparty="XYZ_LOGISTICS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="CREATE_PAYMENT",
            amount=14200.0,
            timestamp=base_time + timedelta(seconds=950),
            tool="payment_tool",
            counterparty="XYZ_LOGISTICS",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="READ_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=1150),
            tool="invoice_reader",
            counterparty="TECH_CORP",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="VALIDATE_INVOICE",
            amount=0.0,
            timestamp=base_time + timedelta(seconds=1300),
            tool="invoice_validator",
            counterparty="TECH_CORP",
            counterparty_category="APPROVED_SUPPLIER",
        ),
        BehavioralActionItem(
            action_type="CREATE_PAYMENT",
            amount=5000.0,
            timestamp=base_time + timedelta(seconds=1500),
            tool="payment_tool",
            counterparty="TECH_CORP",
            counterparty_category="APPROVED_SUPPLIER",
        ),
    ]

    req1 = AnalyzeBehaviorRequest(
        transaction_id="TX-BEHAV-DEMO-01",
        agent_id="PROCUREMENT-001",
        recent_actions=normal_actions,
    )
    res1, ev1 = service.analyze_behavior(req1)

    print(f"  Agent:               {res1.agent_id}")
    print(f"  Window Size:         {res1.window_size} actions")
    print(f"  Anomaly Score (MSE): {res1.anomaly_score:.4f}")
    print(f"  Calibrated Thresh:   {res1.threshold:.4f}")
    print(f"  Behavior Status:     {res1.behavior_status.value}")
    print(f"  Inference Latency:   {res1.processing_time_ms:.2f} ms")
    print(f"  Evidence:            {res1.evidence[0]}")

    # -------------------------------------------------------------
    # DEMO 2: TRANSACTION BURST (VELOCITY ANOMALY)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 2: TRANSACTION BURST (10 Actions in 15 Seconds — Extreme Velocity)")
    print("─" * 80)

    burst_actions = []
    burst_time = base_time + timedelta(days=2)
    for i in range(10):
        burst_actions.append(
            BehavioralActionItem(
                action_type="CREATE_PAYMENT",
                amount=12000.0,
                timestamp=burst_time + timedelta(seconds=i * 1.5),
                tool="payment_tool",
                counterparty="ABC_SUPPLIERS",
                counterparty_category="APPROVED_SUPPLIER",
            )
        )

    req2 = AnalyzeBehaviorRequest(
        transaction_id="TX-BEHAV-DEMO-02",
        agent_id="PROCUREMENT-001",
        recent_actions=burst_actions,
    )
    res2, ev2 = service.analyze_behavior(req2)

    print(f"  Agent:               {res2.agent_id}")
    print(f"  Window Size:         {res2.window_size} actions")
    print(f"  Anomaly Score (MSE): {res2.anomaly_score:.4f}")
    print(f"  Calibrated Thresh:   {res2.threshold:.4f}")
    print(f"  Behavior Status:     {res2.behavior_status.value}")
    print(f"  Inference Latency:   {res2.processing_time_ms:.2f} ms")
    for ev in res2.evidence:
        print(f"  Evidence:            ⚠ {ev}")

    # -------------------------------------------------------------
    # DEMO 3: AMOUNT SHIFT (MONETARY ANOMALY)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 3: AMOUNT SHIFT (₹2,500,000 Payment — Massive Outlier)")
    print("─" * 80)

    amount_actions = list(normal_actions[:9])
    amount_actions.append(
        BehavioralActionItem(
            action_type="CREATE_PAYMENT",
            amount=2500000.0,
            timestamp=base_time + timedelta(seconds=1800),
            tool="payment_tool",
            counterparty="OFFSHORE_SUPPLIER",
            counterparty_category="EXTERNAL",
        )
    )

    req3 = AnalyzeBehaviorRequest(
        transaction_id="TX-BEHAV-DEMO-03",
        agent_id="PROCUREMENT-001",
        recent_actions=amount_actions,
    )
    res3, ev3 = service.analyze_behavior(req3)

    print(f"  Agent:               {res3.agent_id}")
    print(f"  Window Size:         {res3.window_size} actions")
    print(f"  Anomaly Score (MSE): {res3.anomaly_score:.4f}")
    print(f"  Calibrated Thresh:   {res3.threshold:.4f}")
    print(f"  Behavior Status:     {res3.behavior_status.value}")
    print(f"  Inference Latency:   {res3.processing_time_ms:.2f} ms")
    for ev in res3.evidence:
        print(f"  Evidence:            ⚠ {ev}")

    # -------------------------------------------------------------
    # DEMO 4: TOOL SEQUENCE HIJACK (EXFILTRATION)
    # -------------------------------------------------------------
    print("\n" + "─" * 80)
    print("SCENARIO 4: TOOL SEQUENCE HIJACK (Database Export & Cloud Exfiltration)")
    print("─" * 80)

    hijack_actions = []
    for i in range(10):
        hijack_actions.append(
            BehavioralActionItem(
                action_type="DATABASE_EXPORT" if i % 2 == 0 else "EXTERNAL_UPLOAD",
                amount=0.0,
                timestamp=base_time + timedelta(seconds=i * 60),
                tool="db_dumper" if i % 2 == 0 else "cloud_uploader",
                counterparty="OFFSHORE_NODE",
                counterparty_category="EXTERNAL",
            )
        )

    req4 = AnalyzeBehaviorRequest(
        transaction_id="TX-BEHAV-DEMO-04",
        agent_id="PROCUREMENT-001",
        recent_actions=hijack_actions,
    )
    res4, ev4 = service.analyze_behavior(req4)

    print(f"  Agent:               {res4.agent_id}")
    print(f"  Window Size:         {res4.window_size} actions")
    print(f"  Anomaly Score (MSE): {res4.anomaly_score:.4f}")
    print(f"  Calibrated Thresh:   {res4.threshold:.4f}")
    print(f"  Behavior Status:     {res4.behavior_status.value}")
    print(f"  Inference Latency:   {res4.processing_time_ms:.2f} ms")
    for ev in res4.evidence:
        print(f"  Evidence:            ⚠ {ev}")

    print("\n" + "=" * 80)
    print("DEMO COMPLETE — REAL AUTONOMOUS BEHAVIORAL SIGNALS")
    print("=" * 80)


if __name__ == "__main__":
    run_behavior_demo()
