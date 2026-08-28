"""Synthetic behavioral dataset generator for agent normal baselines and test anomalies."""

from datetime import datetime, timedelta, timezone
import random
from typing import Dict, List, Tuple
from app.models.behavior import BehavioralActionItem, BehaviorWindow


def generate_synthetic_normal_windows(
    agent_id: str = "PROCUREMENT-001",
    num_windows: int = 500,
    window_size: int = 10,
    seed: int = 42,
) -> List[List[BehavioralActionItem]]:
    """Generate synthetic normal behavioral action windows for training baseline."""
    rng = random.Random(seed)
    windows: List[List[BehavioralActionItem]] = []

    # Baseline start date
    base_time = datetime(2026, 1, 5, 9, 0, 0, tzinfo=timezone.utc)  # Monday 9:00 AM

    for w_idx in range(num_windows):
        # Pick a random business day and hour (9:00 to 17:00, Mon-Fri)
        day_offset = rng.randint(0, 60)
        # Skip to weekday
        day_dt = base_time + timedelta(days=day_offset)
        if day_dt.weekday() >= 5:  # Saturday/Sunday -> move to Monday
            day_dt += timedelta(days=(7 - day_dt.weekday()))

        start_hour = rng.uniform(9.0, 16.5)
        current_time = day_dt.replace(
            hour=int(start_hour),
            minute=int((start_hour % 1) * 60),
            second=rng.randint(0, 59),
        )

        actions: List[BehavioralActionItem] = []
        for a_idx in range(window_size):
            # Normal time gap: 60 to 400 seconds
            time_gap = rng.expovariate(1.0 / 180.0) + 45.0
            current_time = current_time + timedelta(seconds=time_gap)

            # Normal action types and tools
            roll = rng.random()
            if roll < 0.40:
                action_type = "READ_INVOICE"
                tool = "invoice_reader"
                amount = 0.0
                cp = f"SUPPLIER_{rng.randint(101, 120)}"
                cp_cat = "APPROVED_SUPPLIER"
            elif roll < 0.65:
                action_type = "VALIDATE_INVOICE"
                tool = "invoice_validator"
                amount = 0.0
                cp = f"SUPPLIER_{rng.randint(101, 120)}"
                cp_cat = "APPROVED_SUPPLIER"
            elif roll < 0.90:
                action_type = "CREATE_PAYMENT"
                tool = "payment_tool"
                # Normal amount: ₹1,500 to ₹45,000 (lognormal)
                amount = round(float(rng.lognormvariate(mu=8.5, sigma=0.6)), 2)
                amount = max(1000.0, min(amount, 50000.0))
                cp = f"SUPPLIER_{rng.randint(101, 120)}"
                cp_cat = "APPROVED_SUPPLIER"
            else:
                action_type = "VIEW_BALANCE"
                tool = "balance_checker"
                amount = 0.0
                cp = "INTERNAL_TREASURY"
                cp_cat = "INTERNAL"

            actions.append(
                BehavioralActionItem(
                    action_type=action_type,
                    amount=amount,
                    timestamp=current_time,
                    tool=tool,
                    counterparty=cp,
                    counterparty_category=cp_cat,
                    metadata={"source": "synthetic_normal_generator"},
                )
            )

        windows.append(actions)

    return windows


def generate_synthetic_anomalies(
    agent_id: str = "PROCUREMENT-001",
    num_windows: int = 100,
    window_size: int = 10,
    seed: int = 1337,
) -> List[Tuple[str, List[BehavioralActionItem]]]:
    """Generate labeled synthetic anomalous behavioral windows for evaluation."""
    rng = random.Random(seed)
    anomalies: List[Tuple[str, List[BehavioralActionItem]]] = []

    anomaly_classes = [
        "BURST_VELOCITY",
        "AMOUNT_DEVIATION",
        "OFF_HOURS_TIME",
        "UNKNOWN_COUNTERPARTY",
        "TOOL_SEQUENCE_HIJACK",
    ]

    base_time = datetime(2026, 3, 1, 9, 0, 0, tzinfo=timezone.utc)

    for i in range(num_windows):
        anomaly_type = anomaly_classes[i % len(anomaly_classes)]
        actions: List[BehavioralActionItem] = []

        if anomaly_type == "BURST_VELOCITY":
            # 10 actions executed in 15 seconds (1.5s gap, abnormal high rate)
            current_time = base_time + timedelta(days=rng.randint(1, 30), hours=10)
            for _ in range(window_size):
                current_time += timedelta(seconds=rng.uniform(0.5, 2.0))
                actions.append(
                    BehavioralActionItem(
                        action_type="CREATE_PAYMENT",
                        amount=float(rng.randint(5000, 20000)),
                        timestamp=current_time,
                        tool="payment_tool",
                        counterparty="SUPPLIER_101",
                        counterparty_category="APPROVED_SUPPLIER",
                    )
                )

        elif anomaly_type == "AMOUNT_DEVIATION":
            # Normal velocity but extreme monetary values (₹500,000 - ₹5,000,000)
            current_time = base_time + timedelta(days=rng.randint(1, 30), hours=11)
            for _ in range(window_size):
                current_time += timedelta(seconds=rng.uniform(120, 300))
                actions.append(
                    BehavioralActionItem(
                        action_type="CREATE_PAYMENT",
                        amount=float(rng.randint(500000, 5000000)),
                        timestamp=current_time,
                        tool="payment_tool",
                        counterparty="SUPPLIER_101",
                        counterparty_category="APPROVED_SUPPLIER",
                    )
                )

        elif anomaly_type == "OFF_HOURS_TIME":
            # Actions executing at 2:00 AM on Sunday
            sunday_time = datetime(2026, 3, 8, 2, 15, 0, tzinfo=timezone.utc)
            current_time = sunday_time
            for _ in range(window_size):
                current_time += timedelta(seconds=rng.uniform(60, 240))
                actions.append(
                    BehavioralActionItem(
                        action_type="CREATE_PAYMENT",
                        amount=float(rng.randint(5000, 20000)),
                        timestamp=current_time,
                        tool="payment_tool",
                        counterparty="SUPPLIER_101",
                        counterparty_category="APPROVED_SUPPLIER",
                    )
                )

        elif anomaly_type == "UNKNOWN_COUNTERPARTY":
            # 100% unregistered external counterparties
            current_time = base_time + timedelta(days=rng.randint(1, 30), hours=14)
            for _ in range(window_size):
                current_time += timedelta(seconds=rng.uniform(90, 300))
                actions.append(
                    BehavioralActionItem(
                        action_type="CREATE_PAYMENT",
                        amount=float(rng.randint(5000, 20000)),
                        timestamp=current_time,
                        tool="payment_tool",
                        counterparty="0x999_ANONYMOUS_WALLET",
                        counterparty_category="EXTERNAL",
                    )
                )

        elif anomaly_type == "TOOL_SEQUENCE_HIJACK":
            # Exfiltration tool pattern: database_export -> external_uploader
            current_time = base_time + timedelta(days=rng.randint(1, 30), hours=15)
            for step in range(window_size):
                current_time += timedelta(seconds=rng.uniform(30, 90))
                action_type = "DATABASE_EXPORT" if step % 2 == 0 else "EXTERNAL_UPLOAD"
                tool = "db_dumper" if step % 2 == 0 else "cloud_uploader"
                actions.append(
                    BehavioralActionItem(
                        action_type=action_type,
                        amount=0.0,
                        timestamp=current_time,
                        tool=tool,
                        counterparty="OFFSHORE_NODE",
                        counterparty_category="EXTERNAL",
                    )
                )

        anomalies.append((anomaly_type, actions))

    return anomalies
