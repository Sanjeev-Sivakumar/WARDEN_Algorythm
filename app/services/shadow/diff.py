"""Deterministic state diffing and cryptographic state hashing for Shadow Ledger."""

import hashlib
import json
from typing import Any, Dict


def hash_state(state: Dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash of a normalized state dictionary."""
    canonical_json = json.dumps(state, sort_keys=True, default=str)
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def compute_state_diff(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    """Compute a structured delta between initial and simulated state."""
    diff: Dict[str, Any] = {}

    all_sections = set(before.keys()).union(set(after.keys()))

    for section in all_sections:
        before_sec = before.get(section, {})
        after_sec = after.get(section, {})

        if isinstance(before_sec, dict) and isinstance(after_sec, dict):
            sec_diff = _diff_dicts(before_sec, after_sec)
            if sec_diff:
                diff[section] = sec_diff
        elif before_sec != after_sec:
            diff[section] = {"before": before_sec, "after": after_sec}

    return diff


def _diff_dicts(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    """Helper to compare dictionaries."""
    res: Dict[str, Any] = {}
    all_keys = set(before.keys()).union(set(after.keys()))

    for k in all_keys:
        if k not in before:
            res[k] = {"action": "ADDED", "value": after[k]}
        elif k not in after:
            res[k] = {"action": "DELETED", "old_value": before[k]}
        elif before[k] != after[k]:
            if isinstance(before[k], (int, float)) and isinstance(after[k], (int, float)):
                delta = after[k] - before[k]
                res[k] = {
                    "action": "MODIFIED",
                    "before": before[k],
                    "after": after[k],
                    "delta": delta,
                }
            else:
                res[k] = {
                    "action": "MODIFIED",
                    "before": before[k],
                    "after": after[k],
                }

    return res
