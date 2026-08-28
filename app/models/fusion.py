"""Pydantic data models for Pillar 10 — Risk Fusion & Final Governance Decision."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class GovernanceDecision(str, Enum):
    """Final unified governance authority decision."""

    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    BLOCK = "BLOCK"
    SYSTEM_ERROR = "SYSTEM_ERROR"


class ImpactSeverity(str, Enum):
    """Deterministic classification of simulated consequence impact."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FusionConfidence(str, Enum):
    """Confidence in governance decision based on signal completeness."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RiskContributions(BaseModel):
    """Transparent contribution breakdown of individual security pillars."""

    model_config = ConfigDict(populate_by_name=True)

    semantic_risk: float = Field(default=0.0, description="Normalized risk contribution from semantic intent drift (0-100)")
    behavioral_risk: float = Field(default=0.0, description="Normalized risk contribution from behavioral anomaly (0-100)")
    provenance_risk: float = Field(default=0.0, description="Normalized risk contribution from visual/provenance tampering (0-100)")
    judge_risk: float = Field(default=0.0, description="Normalized risk contribution from LLM Judge advisory (0-100)")
    impact_risk: float = Field(default=0.0, description="Normalized risk contribution from simulated consequence impact (0-100)")
    total_risk_score: float = Field(default=0.0, description="Final weighted composite risk score (0-100)")


class RiskFusionResult(BaseModel):
    """Final structured governance decision produced by Risk Fusion."""

    model_config = ConfigDict(populate_by_name=True)

    fusion_id: str = Field(
        default_factory=lambda: f"FUSION-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this risk fusion evaluation",
    )
    transaction_id: str = Field(..., description="Correlated transaction identifier")
    agent_id: str = Field(..., description="Agent proposing the action")
    intent_id: Optional[str] = Field(default=None, description="Declared intent ID evaluated")
    intent_version: Optional[int] = Field(default=None, description="Declared intent version")
    risk_score: float = Field(..., description="Normalized composite risk score on 0-100 scale")
    impact_severity: ImpactSeverity = Field(..., description="Deterministic consequence classification")
    fusion_confidence: FusionConfidence = Field(..., description="Confidence based on evidence completeness")
    decision: GovernanceDecision = Field(..., description="Definitive decision: ALLOW, REVIEW, BLOCK, SYSTEM_ERROR")
    hard_constraints_violated: List[str] = Field(default_factory=list, description="Hard mandatory violations forcing BLOCK")
    risk_contributions: RiskContributions = Field(..., description="Transparent pillar-by-pillar risk points")
    reasons: List[str] = Field(default_factory=list, description="Explanatory security reasons driving the decision")
    evidence_trace: Dict[str, Any] = Field(default_factory=dict, description="Consolidated multi-pillar forensic evidence")
    policy_decision: Optional[str] = Field(default=None, description="Upstream deterministic policy decision")
    fusion_policy_version: str = Field(default="WARDEN_FUSION_V1", description="Active fusion model and weighting version")
    processing_time_ms: float = Field(default=0.0, description="Fusion calculation latency in milliseconds")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of fusion decision",
    )


class EvaluateRiskFusionRequest(BaseModel):
    """API request payload to evaluate multi-pillar evidence through Risk Fusion."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Unique transaction or action identifier")
    agent_id: str = Field(..., description="Agent proposing the action")
    identity: Optional[Dict[str, Any]] = Field(default=None, description="P1 Identity evidence")
    intent: Optional[Dict[str, Any]] = Field(default=None, description="P2 Intent DNA evidence")
    action: Dict[str, Any] = Field(default_factory=dict, description="P3 Proposed action payload")
    provenance: Optional[Dict[str, Any]] = Field(default=None, description="P4 Provenance evidence")
    visual: Optional[Dict[str, Any]] = Field(default=None, description="P4 Visual firewall evidence")
    semantic: Optional[Dict[str, Any]] = Field(default=None, description="P5 Semantic drift evidence")
    behavior: Optional[Dict[str, Any]] = Field(default=None, description="P6 Behavioral anomaly evidence")
    judge: Optional[Dict[str, Any]] = Field(default=None, description="P7 LLM Judge evidence")
    policy: Optional[Dict[str, Any]] = Field(default=None, description="P8 Policy engine evidence")
    shadow: Optional[Dict[str, Any]] = Field(default=None, description="P9 Shadow Ledger simulation evidence")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Optional runtime context")
