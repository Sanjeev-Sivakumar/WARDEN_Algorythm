"""Layer 2: Intent DNA Layer implementation conforming to BaseLayer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.intent import IntentDNA
from app.services.intent import IntentDNAService
from app.services.intent_registry import IIntentRegistry
from app.services.registry import IAgentRegistry


class IntentDNALayer(BaseLayer):
    """Layer 2: Baseline Intent DNA specification and retrieval layer."""

    def __init__(
        self,
        intent_registry: Optional[IIntentRegistry] = None,
        agent_registry: Optional[IAgentRegistry] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="layer_2_intent_dna",
            layer_name="Intent DNA Layer",
            layer_level=WardenLayer.LAYER_2_INTENT_DNA,
            is_enabled=is_enabled,
        )
        self.service = IntentDNAService(
            intent_registry=intent_registry,
            agent_registry=agent_registry,
        )

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process layer input, retrieve active Intent DNA baseline, and emit event."""
        self.validate_input(input_data)

        intent = self.service.get_active_intent_for_agent(input_data.agent_id)

        if intent:
            event_status = EventStatus.SUCCESS
            payload = {
                "intent_id": intent.intent_id,
                "version": intent.version,
                "objective": intent.objective,
                "allowed_action_types": intent.allowed_action_types,
                "allowed_resources": intent.allowed_resources,
                "allowed_counterparties": intent.allowed_counterparties,
                "constraints": intent.constraints.model_dump(mode="json"),
            }
            metadata = {
                "has_active_intent": True,
                "intent_version": intent.version,
            }
        else:
            event_status = EventStatus.FLAGGED
            payload = {
                "error": f"No active Intent DNA found for agent '{input_data.agent_id}'"
            }
            metadata = {"has_active_intent": False}

        return self.create_event(
            input_data=input_data,
            event_type=EventType.INTENT_PARSED,
            status=event_status,
            payload=payload,
            metadata=metadata,
        )
