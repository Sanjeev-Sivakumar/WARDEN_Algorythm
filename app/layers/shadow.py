"""Layer 9: Shadow Ledger & Transaction Simulation Layer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import WardenEvent, WardenLayer
from app.models.shadow import SimulateActionRequest
from app.services.shadow.shadow_service import ShadowLedgerService


class ShadowLedgerLayer(BaseLayer):
    """Layer 9: Safe pre-execution sandbox simulating proposed actions and state deltas."""

    def __init__(
        self,
        shadow_service: Optional[ShadowLedgerService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="LAYER-009-SHADOW-LEDGER",
            layer_name="Shadow Ledger Simulation",
            layer_level=WardenLayer.LAYER_9_SHADOW_LEDGER,
            is_enabled=is_enabled,
        )
        self.shadow_service = shadow_service or ShadowLedgerService()

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Simulate proposed action on isolated shadow state and return WardenEvent."""
        self.validate_input(input_data)

        req = SimulateActionRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            action=input_data.data.get("action", {}),
            initial_state=input_data.data.get("initial_state"),
        )

        result, event = self.shadow_service.simulate_action(req)
        return event
