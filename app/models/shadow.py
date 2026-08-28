"""Pydantic data models for Pillar 9 — Shadow Ledger & Transaction Simulation."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class SimulationStatus(str, Enum):
    """Execution status of pre-execution state simulation."""

    SIMULATED = "SIMULATED"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    INVALID_ACTION = "INVALID_ACTION"
    SIMULATION_ERROR = "SIMULATION_ERROR"


class SideEffectType(str, Enum):
    """Categorization of simulated side effects."""

    FINANCIAL_DEBIT = "FINANCIAL_DEBIT"
    FINANCIAL_CREDIT = "FINANCIAL_CREDIT"
    RECORD_CREATION = "RECORD_CREATION"
    RECORD_MODIFICATION = "RECORD_MODIFICATION"
    RECORD_DELETION = "RECORD_DELETION"
    PRIVILEGE_ESCALATION = "PRIVILEGE_ESCALATION"
    DATA_ACCESS = "DATA_ACCESS"


class SideEffect(BaseModel):
    """Structured representation of a potential external side effect."""

    model_config = ConfigDict(populate_by_name=True)

    type: SideEffectType = Field(..., description="Classification of the side effect")
    description: str = Field(..., description="Human-readable description of simulated consequence")
    magnitude: Optional[float] = Field(default=None, description="Quantifiable magnitude (e.g. INR amount)")
    target_resource: Optional[str] = Field(default=None, description="Resource or entity affected")


class ImpactSummary(BaseModel):
    """Structured consequence and impact analysis produced by simulation."""

    model_config = ConfigDict(populate_by_name=True)

    state_changed: bool = Field(default=False, description="Whether the action mutates system state")
    financial_delta: float = Field(default=0.0, description="Net financial balance change in INR")
    records_created: int = Field(default=0, description="Number of new records created")
    records_modified: int = Field(default=0, description="Number of existing records modified")
    records_deleted: int = Field(default=0, description="Number of records deleted")
    permissions_changed: int = Field(default=0, description="Number of user/role permissions changed")
    privilege_escalation: bool = Field(default=False, description="Whether action grants elevated privileges")
    data_accessed: bool = Field(default=False, description="Whether sensitive data is read without mutation")
    affected_resources: List[str] = Field(default_factory=list, description="Names of all resources affected")


class ShadowSimulationResult(BaseModel):
    """Structured result produced by the Shadow Ledger simulation engine."""

    model_config = ConfigDict(populate_by_name=True)

    simulation_id: str = Field(
        default_factory=lambda: f"SIM-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this simulation instance",
    )
    transaction_id: str = Field(..., description="Correlated transaction identifier")
    agent_id: str = Field(..., description="Agent proposing the action")
    action_type: str = Field(..., description="Action simulated")
    simulation_status: SimulationStatus = Field(
        ...,
        description="Outcome: SIMULATED, UNSUPPORTED_ACTION, INVALID_ACTION, SIMULATION_ERROR",
    )
    before_state: Dict[str, Any] = Field(default_factory=dict, description="State snapshot prior to simulation")
    after_state: Dict[str, Any] = Field(default_factory=dict, description="Simulated state snapshot after action")
    diff: Dict[str, Any] = Field(default_factory=dict, description="Deterministic delta between before and after")
    side_effects: List[SideEffect] = Field(default_factory=list, description="Structured side effects")
    impact: ImpactSummary = Field(default_factory=ImpactSummary, description="Computed impact metrics")
    before_state_hash: str = Field(default="", description="Cryptographic SHA-256 hash of initial state")
    after_state_hash: str = Field(default="", description="Cryptographic SHA-256 hash of simulated state")
    anomalies: List[str] = Field(default_factory=list, description="Potential simulation anomalies identified")
    processing_time_ms: float = Field(default=0.0, description="Duration of simulation in milliseconds")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of simulation",
    )


class SimulateActionRequest(BaseModel):
    """API request payload to simulate an agent action in the Shadow Ledger."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(..., description="Unique transaction or action identifier")
    agent_id: str = Field(..., description="Agent initiating the action")
    action: Dict[str, Any] = Field(
        ...,
        description="Action payload containing action_type and parameters",
    )
    initial_state: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional override state for deterministic fixture testing",
    )
