"""Layer 6: Behavioral Monitoring & Anomaly Detection Layer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.behavior import AnalyzeBehaviorRequest
from app.models.events import WardenEvent, WardenLayer
from app.services.behavior.behavior_service import BehavioralMonitoringService


class BehavioralMonitoringLayer(BaseLayer):
    """Layer 6: Autoencoder-based temporal behavioral sequence and rate monitoring."""

    def __init__(
        self,
        behavior_service: Optional[BehavioralMonitoringService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="LAYER-006-BEHAVIOR",
            layer_name="Behavioral Monitoring & Anomaly Detection",
            layer_level=WardenLayer.LAYER_6_BEHAVIOR_ANOMALY,
            is_enabled=is_enabled,
        )
        self.behavior_service = behavior_service or BehavioralMonitoringService()

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process an agent's behavioral window and return a standardized WardenEvent."""
        self.validate_input(input_data)

        # Parse request payload from input_data
        recent_actions = input_data.data.get("recent_actions", [])
        window_size = input_data.data.get("window_size", 10)

        req = AnalyzeBehaviorRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            recent_actions=recent_actions,
            window_size=window_size,
        )

        result, event = self.behavior_service.analyze_behavior(req)
        return event
