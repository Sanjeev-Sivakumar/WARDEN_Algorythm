"""Common security event model for WARDEN."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Union
import uuid
from pydantic import BaseModel, ConfigDict, Field


class WardenLayer(str, Enum):
    """Enumeration of WARDEN architectural layers."""

    LAYER_0_FOUNDATION = "layer_0_foundation"
    LAYER_1_IDENTITY = "layer_1_identity"
    LAYER_2_INTENT_DNA = "layer_2_intent_dna"
    LAYER_3_PROVENANCE = "layer_3_provenance"
    LAYER_4_VISUAL_FIREWALL = "layer_4_visual_firewall"
    LAYER_5_INTENT_DRIFT = "layer_5_intent_drift"
    LAYER_6_BEHAVIOR_ANOMALY = "layer_6_behavior_anomaly"
    LAYER_7_LLM_JUDGE = "layer_7_llm_judge"
    LAYER_8_POLICY_ENGINE = "layer_8_policy_engine"
    LAYER_9_SHADOW_LEDGER = "layer_9_shadow_ledger"
    LAYER_10_RISK_FUSION = "layer_10_risk_fusion"
    LAYER_11_FLIGHT_RECORDER = "layer_11_flight_recorder"
    LAYER_12_RICH_CLI = "layer_12_rich_cli"
    LAYER_13_AWS_DEPLOYMENT = "layer_13_aws_deployment"
    LAYER_14_INTEGRATION = "layer_14_integration"


class EventType(str, Enum):
    """Enumeration of standard security event types."""

    FOUNDATION_STARTUP = "FOUNDATION_STARTUP"
    FOUNDATION_HEALTH_CHECK = "FOUNDATION_HEALTH_CHECK"
    IDENTITY_CHECK = "IDENTITY_CHECK"
    INTENT_PARSED = "INTENT_PARSED"
    INTENT_CREATED = "INTENT_CREATED"
    INTENT_UPDATED = "INTENT_UPDATED"
    INTENT_RETRIEVED = "INTENT_RETRIEVED"
    PROVENANCE_RECORDED = "PROVENANCE_RECORDED"
    LINEAGE_NODE_CREATED = "LINEAGE_NODE_CREATED"
    LINEAGE_RELATIONSHIP_CREATED = "LINEAGE_RELATIONSHIP_CREATED"
    VISUAL_ANALYSIS = "VISUAL_ANALYSIS"
    BEHAVIOR_ANALYSIS = "BEHAVIOR_ANALYSIS"
    INTENT_DRIFT = "INTENT_DRIFT"
    LLM_JUDGEMENT = "LLM_JUDGEMENT"
    POLICY_EVALUATION = "POLICY_EVALUATION"
    RISK_DECISION = "RISK_DECISION"
    FLIGHT_RECORD = "FLIGHT_RECORD"
    CUSTOM = "CUSTOM"


class EventStatus(str, Enum):
    """Status outcomes for WARDEN events."""

    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    DENIED = "DENIED"
    FLAGGED = "FLAGGED"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class WardenEvent(BaseModel):
    """Universal structured event model for all WARDEN governance layers."""

    model_config = ConfigDict(
        populate_by_name=True,
        validate_assignment=True,
    )

    event_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Globally unique identifier for the event",
    )
    transaction_id: str = Field(
        ...,
        min_length=1,
        description="Identifier of the financial transaction or action being audited",
    )
    agent_id: str = Field(
        ...,
        min_length=1,
        description="Identifier of the autonomous agent initiating the action",
    )
    layer: Union[WardenLayer, str] = Field(
        ...,
        description="Warden layer producing this event",
    )
    event_type: Union[EventType, str] = Field(
        ...,
        description="Classification category of the governance event",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of event generation",
    )
    status: EventStatus = Field(
        default=EventStatus.SUCCESS,
        description="Operational status or outcome of the layer execution",
    )
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structured, layer-specific payload data",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Contextual metadata (e.g. execution environment, execution time)",
    )

    @classmethod
    def create(
        cls,
        transaction_id: str,
        agent_id: str,
        layer: Union[WardenLayer, str],
        event_type: Union[EventType, str],
        status: EventStatus = EventStatus.SUCCESS,
        payload: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        event_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> "WardenEvent":
        """Convenience factory method to instantiate a WardenEvent."""
        return cls(
            event_id=event_id or str(uuid.uuid4()),
            transaction_id=transaction_id,
            agent_id=agent_id,
            layer=layer,
            event_type=event_type,
            status=status,
            payload=payload if payload is not None else {},
            metadata=metadata if metadata is not None else {},
            timestamp=timestamp or datetime.now(timezone.utc),
        )
