"""Data models for Central WARDEN Runtime Pipeline and Orchestration Context."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.models.fusion import (
    FusionConfidence,
    GovernanceDecision,
    ImpactSeverity,
    RiskContributions,
)


class PillarExecutionMetadata(BaseModel):
    """Execution telemetry and timing for a single security pillar."""

    model_config = ConfigDict(populate_by_name=True)

    pillar_name: str = Field(..., description="Canonical name of the pillar")
    pillar_number: int = Field(..., description="Pillar sequence index (1-10)")
    status: str = Field(..., description="Execution status: SUCCESS, BLOCKED, FLAGGED, UNAVAILABLE, ERROR")
    processing_time_ms: float = Field(default=0.0, description="Execution duration in milliseconds")
    result: Optional[Dict[str, Any]] = Field(default=None, description="Serialized pillar output summary")
    error: Optional[str] = Field(default=None, description="Error message if execution failed")


class WardenTransactionContext(BaseModel):
    """Stateful context traveling through the entire 10-pillar WARDEN pipeline."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Unique transaction correlation identifier")
    agent_id: str = Field(..., description="Agent initiating the action")
    action: Dict[str, Any] = Field(..., description="Proposed tool action payload")
    intent_id: Optional[str] = Field(default=None, description="Active declared intent ID")
    intent_version: Optional[int] = Field(default=None, description="Active declared intent version")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Transaction creation timestamp",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Request metadata and options")
    pillar_results: Dict[str, Any] = Field(default_factory=dict, description="Captured structured pillar outputs")
    pillar_telemetry: List[PillarExecutionMetadata] = Field(default_factory=list, description="Per-pillar timing records")


class WardenDecision(BaseModel):
    """Final unified governance decision returned by the complete WARDEN pipeline."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Correlated transaction identifier")
    agent_id: str = Field(..., description="Agent proposing the action")
    action: Dict[str, Any] = Field(..., description="Evaluated action")
    intent_id: Optional[str] = Field(default=None, description="Declared intent ID")
    intent_version: Optional[int] = Field(default=None, description="Declared intent version")
    final_decision: GovernanceDecision = Field(..., description="Definitive decision: ALLOW, REVIEW, BLOCK, SYSTEM_ERROR")
    risk_score: float = Field(..., description="Normalized composite risk score on 0-100 scale")
    impact_severity: ImpactSeverity = Field(..., description="Classified consequence severity")
    fusion_confidence: FusionConfidence = Field(..., description="Confidence level based on signal completeness")
    execution_status: str = Field(..., description="Pipeline execution outcome: SUCCESS, BLOCKED, REVIEW, SYSTEM_ERROR, PARTIAL")
    blocked_at: Optional[str] = Field(default=None, description="Specific pillar where pipeline halted if blocked early")
    total_processing_time_ms: float = Field(default=0.0, description="Total pipeline latency in milliseconds")
    pillar_latencies: Dict[str, float] = Field(default_factory=dict, description="Latency breakdown per pillar")
    pillar_results: Dict[str, Any] = Field(default_factory=dict, description="Structured outputs from all executed pillars")
    risk_contributions: Optional[RiskContributions] = Field(default=None, description="Risk point breakdown")
    reasons: List[str] = Field(default_factory=list, description="Explanatory reasons driving the decision")
    evidence_trace: Dict[str, Any] = Field(default_factory=dict, description="Consolidated multi-pillar forensic trace")
    lineage_id: str = Field(..., description="Root lineage identifier for causal DAG reconstruction")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of completion",
    )


class WardenEvaluateRequest(BaseModel):
    """Central API request payload to evaluate an agent action through the full WARDEN pipeline."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(..., description="Agent initiating the action")
    action: Dict[str, Any] = Field(..., description="Proposed tool action with action_type and parameters")
    transaction_id: Optional[str] = Field(default=None, description="Optional custom transaction identifier")
    intent_id: Optional[str] = Field(default=None, description="Optional intent ID override")
    image_data: Optional[str] = Field(default=None, description="Optional base64 or file path for visual document")
    image_filename: Optional[str] = Field(default=None, description="Optional filename for visual inspection")
    recent_actions: Optional[List[Dict[str, Any]]] = Field(default=None, description="Optional action window for behavioral analysis")
    fail_fast: Optional[bool] = Field(default=None, description="Optional override to stop early on hard blocks")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Additional runtime context")


class PipelineMetrics(BaseModel):
    """Runtime observability and operational metrics across the 10-pillar pipeline."""

    model_config = ConfigDict(populate_by_name=True)

    total_transactions: int = Field(default=0)
    allowed_transactions: int = Field(default=0)
    reviewed_transactions: int = Field(default=0)
    blocked_transactions: int = Field(default=0)
    system_errors: int = Field(default=0)
    average_latency_ms: float = Field(default=0.0)
    p95_latency_ms: float = Field(default=0.0)
    per_pillar_latency: Dict[str, float] = Field(default_factory=dict)
    semantic_drift_count: int = Field(default=0)
    behavioral_anomaly_count: int = Field(default=0)
    provenance_anomaly_count: int = Field(default=0)
    visual_tampering_count: int = Field(default=0)
    policy_blocks: int = Field(default=0)
    identity_blocks: int = Field(default=0)
    high_impact_transactions: int = Field(default=0)
