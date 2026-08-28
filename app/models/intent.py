"""Intent DNA models for WARDEN Layer 2."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
import uuid
from pydantic import BaseModel, ConfigDict, Field


class IntentConstraints(BaseModel):
    """Operational and financial constraints defined in Intent DNA."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    max_payment_amount: Optional[float] = Field(
        default=None,
        description="Maximum transaction amount permitted under this intent",
    )
    currency: Optional[str] = Field(
        default=None,
        description="Permitted ISO currency code (e.g. INR, USD, EUR)",
    )
    allowed_regions: List[str] = Field(
        default_factory=list,
        description="List of permitted ISO country/region codes",
    )
    allowed_hours: Optional[Dict[str, str]] = Field(
        default=None,
        description="Permitted operational time window (e.g. {'start': '09:00', 'end': '18:00'})",
    )
    max_frequency: Optional[int] = Field(
        default=None,
        description="Maximum allowed actions per unit time window",
    )
    custom: Dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary domain-specific constraints",
    )


class IntentDNA(BaseModel):
    """Structured, versioned representation of an autonomous agent's baseline intent."""

    model_config = ConfigDict(populate_by_name=True)

    intent_id: str = Field(
        default_factory=lambda: f"INTENT-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for the Intent DNA specification",
    )
    agent_id: str = Field(
        ...,
        min_length=1,
        description="Identifier of the associated registered agent",
    )
    objective: str = Field(
        ...,
        min_length=1,
        description="Declared high-level business objective of the agent",
    )
    allowed_action_types: List[str] = Field(
        default_factory=list,
        description="Action types expected as part of fulfilling this objective",
    )
    allowed_resources: List[str] = Field(
        default_factory=list,
        description="Systems and resources the agent is expected to access",
    )
    allowed_counterparties: List[str] = Field(
        default_factory=list,
        description="Approved external or internal counterparty categories",
    )
    constraints: IntentConstraints = Field(
        default_factory=IntentConstraints,
        description="Operational constraints bounding this intent",
    )
    version: int = Field(
        default=1,
        ge=1,
        description="Incremental positive integer version of this intent",
    )
    is_active: bool = Field(
        default=True,
        description="Whether this version is currently the active baseline for the agent",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when this version was created",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the latest update",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Audit metadata and tagging",
    )


class CreateIntentRequest(BaseModel):
    """API payload for establishing a new agent Intent DNA."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(
        default="",
        description="Identifier of the agent to bind this intent to",
    )
    objective: str = Field(
        default="",
        description="High-level purpose of the agent",
    )
    allowed_action_types: List[str] = Field(
        default_factory=list,
        description="Permitted action categories",
    )
    allowed_resources: List[str] = Field(
        default_factory=list,
        description="Expected systems and tools",
    )
    allowed_counterparties: List[str] = Field(
        default_factory=list,
        description="Permitted counterparty groups",
    )
    constraints: Union[IntentConstraints, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Constraints specification",
    )
    intent_id: Optional[str] = Field(
        default=None,
        description="Optional explicit intent identifier",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Contextual metadata",
    )


class UpdateIntentRequest(BaseModel):
    """API payload for updating an Intent DNA, generating an incremental version."""

    model_config = ConfigDict(populate_by_name=True)

    objective: Optional[str] = Field(
        default=None,
        description="Updated high-level purpose",
    )
    allowed_action_types: Optional[List[str]] = Field(
        default=None,
        description="Updated permitted action types",
    )
    allowed_resources: Optional[List[str]] = Field(
        default=None,
        description="Updated expected resources",
    )
    allowed_counterparties: Optional[List[str]] = Field(
        default=None,
        description="Updated counterparty boundaries",
    )
    constraints: Optional[Union[IntentConstraints, Dict[str, Any]]] = Field(
        default=None,
        description="Updated constraints",
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Updated metadata",
    )


class IntentSnapshot(BaseModel):
    """Audit snapshot of active Intent DNA attached to governance decisions."""

    model_config = ConfigDict(populate_by_name=True)

    intent_id: str = Field(..., description="Identifier of the Intent DNA")
    agent_id: str = Field(..., description="Agent identifier")
    version: int = Field(..., description="Active intent version number")
    objective: str = Field(..., description="Declared objective")
    allowed_action_types: List[str] = Field(default_factory=list)
    allowed_resources: List[str] = Field(default_factory=list)
    allowed_counterparties: List[str] = Field(default_factory=list)
    constraints: IntentConstraints = Field(default_factory=IntentConstraints)
    retrieved_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of snapshot capture",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)
