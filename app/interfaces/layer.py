"""Generic layer contract and interface for all WARDEN governance layers."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Union
from pydantic import BaseModel, ConfigDict, Field
from app.core.exceptions import LayerDisabledError, WardenValidationError
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer


class LayerInput(BaseModel):
    """Standardized input passed to any WARDEN governance layer."""

    model_config = ConfigDict(populate_by_name=True)

    transaction_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the financial transaction",
    )
    agent_id: str = Field(
        ...,
        min_length=1,
        description="Identifier of the autonomous financial agent",
    )
    data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Input payload specific to the layer's analysis scope",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Auxiliary context and environmental metadata",
    )


class BaseLayer(ABC):
    """Abstract base class establishing the contract for all WARDEN layers."""

    def __init__(
        self,
        layer_id: str,
        layer_name: str,
        layer_level: Union[WardenLayer, str],
        is_enabled: bool = True,
    ) -> None:
        self.layer_id = layer_id
        self.layer_name = layer_name
        self.layer_level = layer_level
        self.is_enabled = is_enabled

    def validate_input(self, input_data: LayerInput) -> None:
        """Validate standard layer input requirements."""
        if not self.is_enabled:
            raise LayerDisabledError(
                f"Layer '{self.layer_name}' is currently disabled.",
                layer_name=self.layer_name,
            )
        if not input_data.transaction_id or not input_data.transaction_id.strip():
            raise WardenValidationError("Transaction ID cannot be empty.")
        if not input_data.agent_id or not input_data.agent_id.strip():
            raise WardenValidationError("Agent ID cannot be empty.")

    def create_event(
        self,
        input_data: LayerInput,
        event_type: Union[EventType, str],
        status: EventStatus = EventStatus.SUCCESS,
        payload: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> WardenEvent:
        """Create a standardized WardenEvent stamped by this layer."""
        merged_metadata = dict(input_data.metadata)
        if metadata:
            merged_metadata.update(metadata)
        merged_metadata["layer_id"] = self.layer_id
        merged_metadata["layer_name"] = self.layer_name

        return WardenEvent.create(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            layer=self.layer_level,
            event_type=event_type,
            status=status,
            payload=payload if payload is not None else {},
            metadata=merged_metadata,
        )

    @abstractmethod
    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process input data and produce a structured governance event."""
        raise NotImplementedError("Each layer must implement process().")

    async def process_async(self, input_data: LayerInput) -> WardenEvent:
        """Asynchronously process input data. Default implementation delegates to process()."""
        return self.process(input_data)
