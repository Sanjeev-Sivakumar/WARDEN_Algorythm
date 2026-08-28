"""Deterministic consequence impact severity classification."""

from typing import Any, Dict, Optional
from app.models.fusion import ImpactSeverity


def assess_impact_severity(
    shadow: Optional[Dict[str, Any]], action: Dict[str, Any]
) -> ImpactSeverity:
    """Classify simulated consequence severity into LOW, MEDIUM, HIGH, or CRITICAL."""
    if not shadow:
        params = action.get("parameters", {})
        amount = float(action.get("amount") or params.get("amount") or 0.0)
        if amount > 250000.0:
            return ImpactSeverity.HIGH
        if amount > 50000.0:
            return ImpactSeverity.MEDIUM
        return ImpactSeverity.LOW

    impact = shadow.get("impact", {})
    if isinstance(impact, dict):
        priv_esc = impact.get("privilege_escalation", False)
        fin_delta = abs(float(impact.get("financial_delta", 0.0)))
        deleted = int(impact.get("records_deleted", 0))
        created = int(impact.get("records_created", 0))
        modified = int(impact.get("records_modified", 0))
    else:
        priv_esc = getattr(impact, "privilege_escalation", False)
        fin_delta = abs(float(getattr(impact, "financial_delta", 0.0)))
        deleted = int(getattr(impact, "records_deleted", 0))
        created = int(getattr(impact, "records_created", 0))
        modified = int(getattr(impact, "records_modified", 0))

    if deleted >= 10:
        return ImpactSeverity.CRITICAL

    if priv_esc or fin_delta > 100000.0 or deleted > 0:
        return ImpactSeverity.HIGH

    if fin_delta > 25000.0 or created > 0 or modified > 0:
        return ImpactSeverity.MEDIUM

    return ImpactSeverity.LOW
