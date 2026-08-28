"""Pydantic data models for Pillar 8 — Deterministic Policy Enforcement."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class PolicyDecision(str, Enum):
    """Deterministic policy enforcement decisions."""

    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    BLOCK = "BLOCK"
    POLICY_ERROR = "POLICY_ERROR"
    POLICY_UNAVAILABLE = "POLICY_UNAVAILABLE"


class PolicyInput(BaseModel):
    """Normalized policy input schema aggregating governance signals for deterministic evaluation."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Unique transaction or action identifier")
    agent_id: str = Field(..., description="Target autonomous agent identifier")
    identity: Dict[str, Any] = Field(
        default_factory=lambda: {"authorized": True},
        description="Pillar 1 Identity verification state",
    )
    intent: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Pillar 2 Declared Intent DNA metadata",
    )
    action: Dict[str, Any] = Field(
        ...,
        description="Proposed action details (action_type, tool, amount, counterparty)",
    )
    provenance: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"risk": "LOW"},
        description="Pillars 3 & 4 Causal lineage and visual forensic indicators",
    )
    semantic: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"status": "MATCH", "similarity": 1.0},
        description="Pillar 5 Semantic intent drift signals",
    )
    behavior: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"status": "NORMAL", "anomaly_score": 0.0},
        description="Pillar 6 Temporal behavioral anomaly signals",
    )
    judge: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"verdict": "ALLOW_RECOMMENDATION"},
        description="Pillar 7 Contextual LLM Judge recommendation",
    )
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Auxiliary operational context",
    )


class PolicyResult(BaseModel):
    """Structured result produced by the Deterministic Policy Engine."""

    model_config = ConfigDict(populate_by_name=True)

    policy_analysis_id: str = Field(
        default_factory=lambda: f"POLICY-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this policy evaluation",
    )
    transaction_id: str = Field(..., description="Transaction or action identifier")
    agent_id: str = Field(..., description="Agent evaluated")
    policy_version: str = Field(default="WARDEN_POLICY_V1", description="Policy version used")
    decision: PolicyDecision = Field(
        ...,
        description="Deterministic decision: ALLOW, REVIEW, BLOCK, POLICY_ERROR, POLICY_UNAVAILABLE",
    )
    matched_rules: List[str] = Field(
        default_factory=list,
        description="Names of all policy rules evaluated and triggered",
    )
    violations: List[str] = Field(
        default_factory=list,
        description="Hard policy violations resulting in BLOCK decision",
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Policy warnings resulting in REVIEW requirement",
    )
    evidence_summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Compact summary of normalized evidence used in evaluation",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Duration in milliseconds for deterministic policy evaluation",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of evaluation",
    )


class EvaluatePolicyRequest(BaseModel):
    """API request payload to evaluate deterministic security policy."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Transaction or action identifier")
    agent_id: str = Field(..., description="Agent identifier")
    identity: Optional[Dict[str, Any]] = Field(default=None)
    intent: Optional[Dict[str, Any]] = Field(default=None)
    action: Dict[str, Any] = Field(...)
    provenance: Optional[Dict[str, Any]] = Field(default=None)
    semantic: Optional[Dict[str, Any]] = Field(default=None)
    behavior: Optional[Dict[str, Any]] = Field(default=None)
    judge: Optional[Dict[str, Any]] = Field(default=None)
    context: Dict[str, Any] = Field(default_factory=dict)
