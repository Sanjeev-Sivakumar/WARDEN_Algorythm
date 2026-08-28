"""Semantic Intent Drift data models for WARDEN Layer 5."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.models.identity import Action


class SemanticStatus(str, Enum):
    """Semantic alignment classification between proposed Action and declared Intent DNA."""

    MATCH = "MATCH"
    REVIEW = "REVIEW"
    DRIFT = "DRIFT"
    UNAVAILABLE = "UNAVAILABLE"


class SemanticThresholds(BaseModel):
    """Configurable baseline thresholds for semantic triage."""

    model_config = ConfigDict(populate_by_name=True)

    high_threshold: float = Field(
        default=0.75,
        ge=-1.0,
        le=1.0,
        description="Minimum cosine similarity required for immediate MATCH classification",
    )
    low_threshold: float = Field(
        default=0.45,
        ge=-1.0,
        le=1.0,
        description="Threshold below which action is flagged as severe DRIFT",
    )


class SemanticEvidence(BaseModel):
    """Diagnostic evidence and representations generated during semantic drift evaluation."""

    model_config = ConfigDict(populate_by_name=True)

    intent_representation: str = Field(
        ...,
        description="Natural language summary constructed from Intent DNA baseline",
    )
    action_representation: str = Field(
        ...,
        description="Natural language summary constructed from proposed Action",
    )
    raw_similarity: Optional[float] = Field(
        default=None,
        description="Raw cosine similarity between intent and action vectors",
    )
    thresholds_used: Dict[str, float] = Field(
        default_factory=dict,
        description="Threshold configuration active during evaluation",
    )
    notes: Optional[str] = Field(
        default=None,
        description="Diagnostic explanation or error details",
    )


class SemanticDriftResult(BaseModel):
    """Structured evaluation output produced by Layer 5 Semantic Drift Detection."""

    model_config = ConfigDict(populate_by_name=True)

    analysis_id: str = Field(
        default_factory=lambda: f"DRIFT-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this semantic drift evaluation",
    )
    transaction_id: str = Field(
        ...,
        description="Correlated transaction identifier",
    )
    agent_id: str = Field(
        ...,
        description="Identifier of the agent requesting the action",
    )
    intent_id: str = Field(
        ...,
        description="Identifier of the Intent DNA evaluated against",
    )
    intent_version: int = Field(
        ...,
        description="Version number of the Intent DNA evaluated against",
    )
    model_name: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Name of the sentence embedding model",
    )
    similarity: Optional[float] = Field(
        default=None,
        description="Measured cosine similarity in [-1.0, 1.0]",
    )
    semantic_status: SemanticStatus = Field(
        ...,
        description="Triage status (MATCH, REVIEW, DRIFT, UNAVAILABLE)",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Execution duration in milliseconds",
    )
    thresholds: SemanticThresholds = Field(
        default_factory=SemanticThresholds,
        description="Thresholds used for classification",
    )
    evidence: SemanticEvidence = Field(
        ...,
        description="Underlying representation strings and diagnostic evidence",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of analysis",
    )
    provenance_id: Optional[str] = Field(
        default=None,
        description="Layer 3 ProvenanceRecord reference",
    )
    lineage_node_ids: List[str] = Field(
        default_factory=list,
        description="Layer 3 LineageNode IDs in causal DAG",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Execution diagnostics",
    )


class AnalyzeDriftRequest(BaseModel):
    """API payload for requesting semantic drift analysis on an action."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(
        ...,
        min_length=1,
        description="Correlation transaction ID",
    )
    agent_id: str = Field(
        ...,
        min_length=1,
        description="Agent identifier",
    )
    action: Action = Field(
        ...,
        description="Proposed action to evaluate",
    )
    intent_id: Optional[str] = Field(
        default=None,
        description="Optional specific Intent DNA ID (defaults to active intent)",
    )
    intent_version: Optional[int] = Field(
        default=None,
        description="Optional specific Intent DNA version",
    )
    thresholds: Optional[SemanticThresholds] = Field(
        default=None,
        description="Optional custom threshold overrides",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Contextual metadata",
    )


class BatchAnalyzeDriftRequest(BaseModel):
    """API payload for evaluating multiple actions in batch."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Correlation transaction ID")
    agent_id: str = Field(..., description="Agent identifier")
    actions: List[Action] = Field(..., min_length=1, description="List of proposed actions")
    thresholds: Optional[SemanticThresholds] = Field(default=None)


class BatchAnalyzeDriftResponse(BaseModel):
    """API response for batch semantic drift evaluation."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Transaction ID")
    agent_id: str = Field(..., description="Agent ID")
    results: List[SemanticDriftResult] = Field(..., description="List of individual evaluation results")
    total_actions: int = Field(default=0)
    match_count: int = Field(default=0)
    review_count: int = Field(default=0)
    drift_count: int = Field(default=0)
