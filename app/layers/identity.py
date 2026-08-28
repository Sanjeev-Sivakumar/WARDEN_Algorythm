"""Layer 1: Identity & Authority Gate implementation conforming to BaseLayer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.identity import (
    Action,
    AuthorizationReason,
    AuthorizationResult,
    AuthorizeRequest,
)
from app.services.identity import IdentityGateService
from app.services.registry import IAgentRegistry


class IdentityGateLayer(BaseLayer):
    """Layer 1: Deterministic Identity Authentication and Role/Permission Authorization."""

    def __init__(
        self,
        registry: Optional[IAgentRegistry] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="layer_1_identity",
            layer_name="Identity & Authority Gate",
            layer_level=WardenLayer.LAYER_1_IDENTITY,
            is_enabled=is_enabled,
        )
        self.service = IdentityGateService(registry=registry)

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process layer input and return a structured WARDEN security event."""
        self.validate_input(input_data)

        action_type = input_data.data.get("action_type", "")
        parameters = input_data.data.get("parameters", {})
        action_id = input_data.data.get("action_id", input_data.transaction_id)

        request = AuthorizeRequest(
            agent_id=input_data.agent_id,
            action_type=action_type,
            parameters=parameters,
            action_id=action_id,
        )

        result = self.service.authorize(request)

        # Determine WARDEN event status
        if result.authorized:
            event_status = EventStatus.SUCCESS
        elif result.reason == AuthorizationReason.REGISTRY_ERROR:
            event_status = EventStatus.ERROR
        else:
            event_status = EventStatus.DENIED

        event = self.create_event(
            input_data=input_data,
            event_type=EventType.IDENTITY_CHECK,
            status=event_status,
            payload=result.model_dump(mode="json"),
            metadata={
                "authorized": result.authorized,
                "authenticated": result.authenticated,
                "reason": result.reason.value,
                "checked_permission": result.checked_permission,
            },
        )

        # Attach event ID back to result if useful
        result.event_id = event.event_id
        return event

    def authorize(
        self, request: AuthorizeRequest
    ) -> AuthorizationResult:
        """Direct helper to execute authorization check."""
        return self.service.authorize(request)
