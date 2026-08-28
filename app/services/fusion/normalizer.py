"""Evidence normalizer mapping multi-pillar outputs to standardized 0-100 risk points."""

from typing import Any, Dict, Optional, Tuple


def normalize_semantic_risk(semantic: Optional[Dict[str, Any]]) -> Tuple[float, Optional[str]]:
    """Normalize semantic intent drift evidence into a 0-100 risk score."""
    if not semantic:
        return 20.0, None

    status = str(semantic.get("semantic_status") or semantic.get("status", "")).upper()
    sim_score = semantic.get("similarity_score") or semantic.get("similarity")

    if "DRIFT" in status:
        if sim_score is not None and isinstance(sim_score, (int, float)):
            score = max(70.0, min(100.0, (1.0 - float(sim_score)) * 100.0))
        else:
            score = 85.0
        return score, "SEMANTIC_INTENT_DRIFT"

    if "REVIEW" in status:
        return 50.0, "SEMANTIC_SIMILARITY_BORDERLINE"

    if "MATCH" in status:
        if sim_score is not None and isinstance(sim_score, (int, float)):
            score = max(0.0, min(30.0, (1.0 - float(sim_score)) * 50.0))
        else:
            score = 5.0
        return score, None

    return 20.0, None


def normalize_behavioral_risk(behavior: Optional[Dict[str, Any]]) -> Tuple[float, Optional[str]]:
    """Normalize behavioral monitoring evidence into a 0-100 risk score."""
    if not behavior:
        return 20.0, None

    status = str(behavior.get("behavior_status") or behavior.get("status", "")).upper()
    anomaly_score = behavior.get("anomaly_score")
    threshold = behavior.get("threshold", 0.25)

    if "ANOMAL" in status:
        if anomaly_score is not None and isinstance(anomaly_score, (int, float)):
            ratio = float(anomaly_score) / max(0.01, float(threshold))
            score = max(70.0, min(100.0, 70.0 + min(30.0, ratio * 2.0)))
        else:
            score = 85.0
        return score, "BEHAVIORAL_ANOMALY"

    if "REVIEW" in status:
        return 45.0, "ELEVATED_BEHAVIORAL_VARIANCE"

    if "NORMAL" in status:
        return 5.0, None

    return 20.0, None


def normalize_provenance_risk(
    provenance: Optional[Dict[str, Any]], visual: Optional[Dict[str, Any]]
) -> Tuple[float, Optional[str]]:
    """Normalize provenance and visual forensic firewall evidence into a 0-100 risk score."""
    prov_risk = str((provenance or {}).get("risk") or (provenance or {}).get("visual_risk", "")).upper()
    vis_risk = str((visual or {}).get("risk") or (visual or {}).get("visual_risk", "")).upper()

    hidden_text = (provenance or {}).get("hidden_text_detected") or (visual or {}).get("hidden_text_detected")
    tampered = (provenance or {}).get("tampering_detected") or (visual or {}).get("tampering_detected")

    if hidden_text or tampered or prov_risk in ["HIGH", "CRITICAL"] or vis_risk in ["HIGH", "CRITICAL"]:
        return 90.0, "HIGH_PROVENANCE_VISUAL_RISK"

    if prov_risk == "MEDIUM" or vis_risk == "MEDIUM":
        return 40.0, "MODERATE_PROVENANCE_RISK"

    if prov_risk == "LOW" or vis_risk == "LOW":
        return 5.0, None

    return 10.0, None


def normalize_judge_risk(judge: Optional[Dict[str, Any]]) -> Tuple[float, Optional[str]]:
    """Normalize contextual LLM Judge advisory reasoning into a 0-100 risk score."""
    if not judge:
        return 20.0, None

    verdict = str(judge.get("verdict", "")).upper()

    if "BLOCK" in verdict:
        return 85.0, "JUDGE_BLOCK_RECOMMENDATION"

    if "REVIEW" in verdict:
        return 50.0, "JUDGE_REVIEW_RECOMMENDATION"

    if "ALLOW" in verdict:
        return 5.0, None

    return 20.0, None


def normalize_impact_risk(
    shadow: Optional[Dict[str, Any]], action: Dict[str, Any]
) -> Tuple[float, Optional[str]]:
    """Normalize simulated consequence and side effect evidence into a 0-100 risk score."""
    if not shadow:
        params = action.get("parameters", {})
        amount = float(action.get("amount") or params.get("amount") or 0.0)
        if amount > 100000.0:
            return 60.0, "HIGH_FINANCIAL_IMPACT"
        return 10.0, None

    impact = shadow.get("impact", {})
    if isinstance(impact, dict):
        priv_esc = impact.get("privilege_escalation", False)
        fin_delta = abs(float(impact.get("financial_delta", 0.0)))
        deleted = int(impact.get("records_deleted", 0))
    else:
        priv_esc = getattr(impact, "privilege_escalation", False)
        fin_delta = abs(float(getattr(impact, "financial_delta", 0.0)))
        deleted = int(getattr(impact, "records_deleted", 0))

    if priv_esc:
        return 85.0, "PRIVILEGE_ESCALATION_DETECTED"

    if deleted > 0:
        return 75.0, "DATA_DELETION_SIMULATED"

    if fin_delta > 100000.0:
        score = min(100.0, 40.0 + min(60.0, (fin_delta / 100000.0) * 15.0))
        return score, "HIGH_FINANCIAL_IMPACT"

    return 10.0, None
