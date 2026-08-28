"""Identity and Authority data models for WARDEN Layer 1."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set
import uuid
from pydantic import BaseModel, ConfigDict, Field


class AgentStatus(str, Enum):
    """Operational status of an autonomous agent."""

    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class AuthorizationReason(str, Enum):
    """Machine-readable reason codes for authorization decisions."""

    ACTION_AUTHORIZED = "ACTION_AUTHORIZED"
    UNKNOWN_AGENT = "UNKNOWN_AGENT"
    INVALID_REQUEST = "INVALID_REQUEST"
    AGENT_SUSPENDED = "AGENT_SUSPENDED"
    AGENT_REVOKED = "AGENT_REVOKED"
    ACTION_NOT_PERMITTED = "ACTION_NOT_PERMITTED"
    INVALID_ACTION = "INVALID_ACTION"
    REGISTRY_ERROR = "REGISTRY_ERROR"


class Agent(BaseModel):
    """Autonomous agent identity and authorization profile."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the agent (e.g. PROCUREMENT-001)",
    )
    agent_name: str = Field(
        ...,
        min_length=1,
        description="Human-readable name of the agent",
    )
    role: str = Field(
        ...,
        min_length=1,
        description="Functional role assigned to the agent (e.g. procurement, finance)",
    )
    status: AgentStatus = Field(
        default=AgentStatus.ACTIVE,
        description="Current operational lifecycle status of the agent",
    )
    permissions: Set[str] = Field(
        default_factory=set,
        description="Set of action permissions granted to this agent",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Contextual metadata for the agent profile",
    )


class Action(BaseModel):
    """Structured representation of an action requested by an agent."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    action_id: str = Field(
        default_factory=lambda: f"ACT-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for the requested action",
    )
    action_type: str = Field(
        default="",
        description="Type of action requested (e.g. CREATE_PAYMENT, READ_INVOICE)",
    )
    agent_id: str = Field(
        default="",
        description="Identifier of the agent requesting the action",
    )
    description: Optional[str] = Field(
        default="",
        description="Semantic description or intent of the requested action",
    )
    amount: Optional[float] = Field(
        default=None,
        description="Financial amount involved in the action if applicable",
    )
    currency: Optional[str] = Field(
        default="INR",
        description="Currency code for financial actions",
    )
    counterparty: Optional[str] = Field(
        default=None,
        description="Target vendor, counterparty, or account",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the action was requested",
    )
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Generic parameters associated with the action",
    )


class AuthorizeRequest(BaseModel):
    """API request payload for evaluating agent authorization."""

    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(
        default="",
        description="Identifier of the requesting agent",
    )
    action_type: str = Field(
        default="",
        description="Requested action type",
    )
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Action-specific parameters",
    )
    action_id: Optional[str] = Field(
        default=None,
        description="Optional action identifier",
    )


class AuthorizationResult(BaseModel):
    """Deterministic authorization result produced by Identity Gate."""

    model_config = ConfigDict(populate_by_name=True)

    action_id: Optional[str] = Field(
        default=None,
        description="Identifier of the evaluated action",
    )
    agent_id: str = Field(
        ...,
        description="Identifier of the agent evaluated",
    )
    authenticated: bool = Field(
        ...,
        description="Whether the agent identity was verified in the registry",
    )
    authorized: bool = Field(
        ...,
        description="Whether the requested action is permitted for the agent",
    )
    reason: AuthorizationReason = Field(
        ...,
        description="Machine-readable rationale code for the authorization decision",
    )
    checked_permission: Optional[str] = Field(
        default=None,
        description="The specific permission checked during evaluation",
    )
    agent_status: Optional[AgentStatus] = Field(
        default=None,
        description="Agent operational status at the time of evaluation",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the authorization decision",
    )
    event_id: Optional[str] = Field(
        default=None,
        description="Associated WARDEN security event identifier",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Evidence and diagnostic metadata",
    )
