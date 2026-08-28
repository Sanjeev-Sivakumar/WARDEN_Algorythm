"""Layer 10: Risk Fusion & Final Governance Decision Layer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import WardenEvent, WardenLayer
from app.models.fusion import EvaluateRiskFusionRequest
from app.services.fusion.fusion_service import RiskFusionService


class RiskFusionLayer(BaseLayer):
    """Layer 10: Final analytical authority fusing multi-pillar signals into definitive governance decisions."""

    def __init__(
        self,
        fusion_service: Optional[RiskFusionService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="LAYER-010-RISK-FUSION",
            layer_name="Risk Fusion & Final Governance",
            layer_level=WardenLayer.LAYER_10_RISK_FUSION,
            is_enabled=is_enabled,
        )
        self.fusion_service = fusion_service or RiskFusionService()

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Synthesize multi-pillar evidence and return standardized WardenEvent."""
        self.validate_input(input_data)

        req = EvaluateRiskFusionRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            identity=input_data.data.get("identity"),
            intent=input_data.data.get("intent"),
            action=input_data.data.get("action", {}),
            provenance=input_data.data.get("provenance"),
            visual=input_data.data.get("visual"),
            semantic=input_data.data.get("semantic"),
            behavior=input_data.data.get("behavior"),
            judge=input_data.data.get("judge"),
            policy=input_data.data.get("policy"),
            shadow=input_data.data.get("shadow"),
            context=input_data.metadata,
        )

        result, event = self.fusion_service.evaluate_fusion(req)
        return event
