"""Pydantic data models for Pillar 7 — LLM Contextual Security Judge."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class JudgeVerdict(str, Enum):
    """Controlled vocabulary of recommendations produced by the LLM Judge."""

    ALLOW_RECOMMENDATION = "ALLOW_RECOMMENDATION"
    REVIEW_RECOMMENDATION = "REVIEW_RECOMMENDATION"
    BLOCK_RECOMMENDATION = "BLOCK_RECOMMENDATION"
    UNAVAILABLE = "UNAVAILABLE"
    ERROR = "ERROR"


class TokenUsage(BaseModel):
    """Token consumption metrics for LLM audit."""

    model_config = ConfigDict(populate_by_name=True)

    input_tokens: Optional[int] = Field(default=None, description="Prompt token count")
    output_tokens: Optional[int] = Field(default=None, description="Completion token count")
    total_tokens: Optional[int] = Field(default=None, description="Total tokens consumed")


class JudgeRequest(BaseModel):
    """Structured request payload encapsulating evidence from Pillars 1–6 for contextual evaluation."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Unique transaction or action identifier")
    agent_id: str = Field(..., description="Target autonomous agent identifier")
    intent: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Declared Intent DNA (objective, constraints, version)",
    )
    action: Dict[str, Any] = Field(
        ...,
        description="Proposed action details (action_type, tool, amount, counterparty, parameters)",
    )
    identity_evidence: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Pillar 1 evidence: is_authorized, role, allowed_tools",
    )
    provenance_evidence: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Pillars 3 & 4 evidence: source_type, visual_risk, hidden_text, ELA flags",
    )
    semantic_evidence: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Pillar 5 evidence: similarity_score, drift status, cached baseline version",
    )
    behavioral_evidence: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Pillar 6 evidence: anomaly_score, threshold, behavior_status, window_size",
    )
    contextual_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional contextual metadata",
    )


class JudgeResult(BaseModel):
    """Structured reasoning output produced by the LLM Judge."""

    model_config = ConfigDict(populate_by_name=True)

    analysis_id: str = Field(
        default_factory=lambda: f"JUDGE-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this Judge analysis",
    )
    transaction_id: str = Field(..., description="Transaction or action identifier")
    agent_id: str = Field(..., description="Agent evaluated")
    provider: str = Field(default="groq", description="LLM provider name")
    model_name: str = Field(..., description="Configured model identifier")
    verdict: JudgeVerdict = Field(
        ...,
        description="Judge recommendation: ALLOW_RECOMMENDATION, REVIEW_RECOMMENDATION, BLOCK_RECOMMENDATION, UNAVAILABLE, ERROR",
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Self-assessed confidence in the recommendation given the evidence (0.0 to 1.0)",
    )
    reasoning_summary: str = Field(
        ...,
        description="Concise audit rationale explaining the contextual security findings",
    )
    evidence_used: List[str] = Field(
        default_factory=list,
        description="List of specific evidence signal keys cited in reasoning",
    )
    concerns: List[str] = Field(
        default_factory=list,
        description="Identified security concerns, contradictions, or suspicious patterns",
    )
    recommendation: str = Field(
        default="",
        description="Actionable operational advice for human operators or downstream risk fusion",
    )
    token_usage: Optional[TokenUsage] = Field(
        default=None,
        description="Token consumption metrics if reported by the LLM provider",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Total duration in milliseconds for request prep, LLM inference, and validation",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of evaluation",
    )
