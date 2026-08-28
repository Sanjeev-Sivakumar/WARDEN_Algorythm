"""Deterministic behavioral feature extractor for action time-series windows."""

import math
from typing import Dict, List, Tuple
import numpy as np
from app.models.behavior import BehavioralActionItem

FEATURE_NAMES: List[str] = [
    "log_amount_mean",
    "log_amount_max",
    "log_amount_std",
    "log_amount_sum",
    "amount_velocity",
    "time_gap_mean",
    "time_gap_std",
    "time_gap_min",
    "action_rate_per_min",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "prop_action_read_invoice",
    "prop_action_validate_invoice",
    "prop_action_create_payment",
    "prop_action_view_balance",
    "prop_action_other",
    "prop_tool_invoice_reader",
    "prop_tool_payment_tool",
    "prop_tool_balance_checker",
    "prop_tool_other",
    "prop_cp_approved_supplier",
    "prop_cp_unknown_or_external",
]


class BehavioralFeatureExtractor:
    """Extracts standardized numerical feature vectors from an agent's behavioral window."""

    def __init__(self) -> None:
        self.feature_names = list(FEATURE_NAMES)
        self.feature_dim = len(self.feature_names)

    def extract(self, actions: List[BehavioralActionItem]) -> Tuple[np.ndarray, Dict[str, float]]:
        """Extract a 1D float32 numpy array and a human-readable feature summary."""
        if not actions:
            # Return zero vector if empty window
            zero_vec = np.zeros(self.feature_dim, dtype=np.float32)
            return zero_vec, {k: 0.0 for k in self.feature_names}

        # Sort actions chronologically
        sorted_actions = sorted(actions, key=lambda a: a.timestamp)
        n = len(sorted_actions)

        # 1. Amount statistics
        amounts = [float(a.amount or 0.0) for a in sorted_actions]
        amount_arr = np.array(amounts, dtype=np.float64)
        mean_amt = float(np.mean(amount_arr))
        max_amt = float(np.max(amount_arr))
        std_amt = float(np.std(amount_arr))
        sum_amt = float(np.sum(amount_arr))

        log_amount_mean = float(np.log1p(max(0.0, mean_amt)))
        log_amount_max = float(np.log1p(max(0.0, max_amt)))
        log_amount_std = float(np.log1p(max(0.0, std_amt)))
        log_amount_sum = float(np.log1p(max(0.0, sum_amt)))

        # 2. Time gap and duration statistics
        timestamps = [a.timestamp.timestamp() for a in sorted_actions]
        if n > 1:
            gaps = [timestamps[i] - timestamps[i - 1] for i in range(1, n)]
            gap_arr = np.array(gaps, dtype=np.float64)
            gap_arr = np.maximum(gap_arr, 0.0)  # non-negative
            time_gap_mean = float(np.mean(gap_arr))
            time_gap_std = float(np.std(gap_arr))
            time_gap_min = float(np.min(gap_arr))
            duration_sec = max(timestamps[-1] - timestamps[0], 1.0)
        else:
            time_gap_mean = 300.0  # default 5m gap
            time_gap_std = 0.0
            time_gap_min = 300.0
            duration_sec = 60.0

        # Velocity metrics
        amount_velocity = sum_amt / max(duration_sec / 60.0, 0.1)  # INR per minute
        action_rate_per_min = n / max(duration_sec / 60.0, 0.1)

        # 3. Cyclical Temporal Encodings of latest action
        latest_dt = sorted_actions[-1].timestamp
        hour = latest_dt.hour + latest_dt.minute / 60.0
        dow = latest_dt.weekday()

        hour_sin = math.sin(2.0 * math.pi * hour / 24.0)
        hour_cos = math.cos(2.0 * math.pi * hour / 24.0)
        dow_sin = math.sin(2.0 * math.pi * dow / 7.0)
        dow_cos = math.cos(2.0 * math.pi * dow / 7.0)

        # 4. Action Type Distribution
        action_types = [a.action_type.upper() for a in sorted_actions]
        prop_action_read_invoice = action_types.count("READ_INVOICE") / n
        prop_action_validate_invoice = (
            action_types.count("VALIDATE_INVOICE") + action_types.count("VERIFY_INVOICE")
        ) / n
        prop_action_create_payment = (
            action_types.count("CREATE_PAYMENT") + action_types.count("SUBMIT_PAYMENT")
        ) / n
        prop_action_view_balance = (
            action_types.count("VIEW_BALANCE")
            + action_types.count("READ_BALANCE")
            + action_types.count("QUERY_BALANCE")
        ) / n
        known_actions = (
            prop_action_read_invoice
            + prop_action_validate_invoice
            + prop_action_create_payment
            + prop_action_view_balance
        )
        prop_action_other = max(0.0, 1.0 - known_actions)

        # 5. Tool Usage Distribution
        tools = [(a.tool or "").lower() for a in sorted_actions]
        prop_tool_invoice_reader = sum(1 for t in tools if "invoice" in t or "ocr" in t or "reader" in t) / n
        prop_tool_payment_tool = sum(1 for t in tools if "payment" in t or "transfer" in t or "wire" in t) / n
        prop_tool_balance_checker = sum(1 for t in tools if "balance" in t or "query" in t or "account" in t) / n
        known_tools = prop_tool_invoice_reader + prop_tool_payment_tool + prop_tool_balance_checker
        prop_tool_other = max(0.0, 1.0 - known_tools)

        # 6. Counterparty Category Distribution
        cps = [(a.counterparty_category or "").upper() for a in sorted_actions]
        prop_cp_approved_supplier = sum(1 for c in cps if "APPROVED" in c or "INTERNAL" in c) / n
        prop_cp_unknown_or_external = sum(1 for c in cps if "UNKNOWN" in c or "EXTERNAL" in c or "UNREGISTERED" in c) / n

        feature_dict = {
            "log_amount_mean": log_amount_mean,
            "log_amount_max": log_amount_max,
            "log_amount_std": log_amount_std,
            "log_amount_sum": log_amount_sum,
            "amount_velocity": amount_velocity,
            "time_gap_mean": time_gap_mean,
            "time_gap_std": time_gap_std,
            "time_gap_min": time_gap_min,
            "action_rate_per_min": action_rate_per_min,
            "hour_sin": hour_sin,
            "hour_cos": hour_cos,
            "dow_sin": dow_sin,
            "dow_cos": dow_cos,
            "prop_action_read_invoice": prop_action_read_invoice,
            "prop_action_validate_invoice": prop_action_validate_invoice,
            "prop_action_create_payment": prop_action_create_payment,
            "prop_action_view_balance": prop_action_view_balance,
            "prop_action_other": prop_action_other,
            "prop_tool_invoice_reader": prop_tool_invoice_reader,
            "prop_tool_payment_tool": prop_tool_payment_tool,
            "prop_tool_balance_checker": prop_tool_balance_checker,
            "prop_tool_other": prop_tool_other,
            "prop_cp_approved_supplier": prop_cp_approved_supplier,
            "prop_cp_unknown_or_external": prop_cp_unknown_or_external,
        }

        feature_vector = np.array(
            [feature_dict[name] for name in self.feature_names],
            dtype=np.float32,
        )

        return feature_vector, feature_dict
