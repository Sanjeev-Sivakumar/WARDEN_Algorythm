"""Exports for Pillar 10 — Risk Fusion & Final Governance Decision."""

from app.services.fusion.fusion_service import RiskFusionService
from app.services.fusion.impact_assessor import assess_impact_severity
from app.services.fusion.normalizer import (
    normalize_behavioral_risk,
    normalize_impact_risk,
    normalize_judge_risk,
    normalize_provenance_risk,
    normalize_semantic_risk,
)

__all__ = [
    "RiskFusionService",
    "assess_impact_severity",
    "normalize_semantic_risk",
    "normalize_behavioral_risk",
    "normalize_provenance_risk",
    "normalize_judge_risk",
    "normalize_impact_risk",
]
