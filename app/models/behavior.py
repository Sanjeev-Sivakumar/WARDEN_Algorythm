"""Pydantic data models for Pillar 6 — Behavioral Monitoring & Anomaly Detection."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class BehaviorStatus(str, Enum):
    """Behavioral anomaly classification status."""

    NORMAL = "NORMAL"
    ANOMALOUS = "ANOMALOUS"
    UNAVAILABLE = "UNAVAILABLE"
    ERROR = "ERROR"


class BehavioralActionItem(BaseModel):
    """Single historical or proposed action within a temporal behavior window."""

    model_config = ConfigDict(populate_by_name=True)

    action_type: str = Field(
        ...,
        description="Type of action executed (e.g. READ_INVOICE, CREATE_PAYMENT, VIEW_BALANCE)",
    )
    amount: Optional[float] = Field(
        default=0.0,
        description="Monetary transaction amount if applicable",
    )
    currency: Optional[str] = Field(
        default="INR",
        description="Currency code for financial amount",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the action was requested or executed",
    )
    tool: Optional[str] = Field(
        default=None,
        description="Tool or interface utilized (e.g. invoice_reader, payment_tool, database)",
    )
    counterparty: Optional[str] = Field(
        default=None,
        description="Counterparty identifier or name",
    )
    counterparty_category: Optional[str] = Field(
        default="APPROVED_SUPPLIER",
        description="Category: APPROVED_SUPPLIER, UNKNOWN_SUPPLIER, INTERNAL, EXTERNAL",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Auxiliary contextual metadata",
    )


class BehaviorWindow(BaseModel):
    """Temporal sequence of recent agent actions forming a behavioral window."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(..., description="Unique agent identifier")
    window_size: int = Field(default=10, description="Target window size (number of actions)")
    actions: List[BehavioralActionItem] = Field(
        default_factory=list,
        description="Sequential list of actions in chronological order",
    )


class BehavioralBaselineMetadata(BaseModel):
    """Metadata describing a serialized behavioral autoencoder baseline."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(..., description="Identifier of the agent baseline")
    baseline_version: int = Field(default=1, description="Version of the behavioral baseline")
    model_name: str = Field(default="WARDEN-Behavioral-Autoencoder")
    model_version: str = Field(default="v1.0.0")
    training_timestamp: str = Field(..., description="ISO timestamp of model training")
    feature_names: List[str] = Field(default_factory=list, description="Ordered feature names")
    input_dim: int = Field(..., description="Input feature dimension")
    latent_dim: int = Field(default=8, description="Bottleneck latent dimension")
    threshold_percentile: float = Field(default=95.0, description="Percentile used for threshold")
    threshold_value: float = Field(..., description="Calibrated MSE reconstruction threshold")
    normal_mean_error: float = Field(..., description="Mean reconstruction error on normal data")
    normal_std_error: float = Field(..., description="Std dev of reconstruction error on normal data")
    training_sample_count: int = Field(..., description="Number of normal windows used in training")
    device: str = Field(default="cpu")


class BehavioralAnomalyResult(BaseModel):
    """Structured result produced by the Behavioral Monitoring Autoencoder."""

    model_config = ConfigDict(populate_by_name=True)

    analysis_id: str = Field(
        default_factory=lambda: f"BEHAV-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this behavioral analysis",
    )
    transaction_id: str = Field(
        ...,
        description="Transaction or action correlated with this evaluation",
    )
    agent_id: str = Field(..., description="Target autonomous agent ID")
    window_size: int = Field(..., description="Number of actions in evaluated window")
    model_name: str = Field(default="WARDEN-Behavioral-Autoencoder")
    model_version: str = Field(default="v1.0.0")
    baseline_version: int = Field(default=1)
    anomaly_score: float = Field(
        ...,
        description="MSE reconstruction error between input and autoencoder output",
    )
    threshold: float = Field(
        ...,
        description="Calibrated anomaly threshold for this baseline",
    )
    behavior_status: BehaviorStatus = Field(
        ...,
        description="Classification: NORMAL, ANOMALOUS, UNAVAILABLE, ERROR",
    )
    feature_summary: Dict[str, float] = Field(
        default_factory=dict,
        description="Extracted high-level behavioral statistics (amounts, velocity, gaps)",
    )
    reconstruction_details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Per-feature reconstruction error metrics if available",
    )
    evidence: List[str] = Field(
        default_factory=list,
        description="Human-readable behavioral signals and rationale",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Total duration in milliseconds for feature extraction + neural inference",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of evaluation",
    )


class AnalyzeBehaviorRequest(BaseModel):
    """API payload to analyze an agent's behavioral window."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Current transaction or action identifier")
    agent_id: str = Field(..., description="Agent identifier")
    recent_actions: List[BehavioralActionItem] = Field(
        default_factory=list,
        description="Chronological list of recent actions for this agent",
    )
    window_size: Optional[int] = Field(
        default=10,
        description="Maximum window size to consider",
    )
