"""Layer 8: Deterministic Policy Enforcement Layer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import WardenEvent, WardenLayer
from app.models.policy import EvaluatePolicyRequest
from app.services.policy.policy_service import PolicyEnforcementService


class PolicyEngineLayer(BaseLayer):
    """Layer 8: Deterministic security policy engine enforcing hard constraints and precedence."""

    def __init__(
        self,
        policy_service: Optional[PolicyEnforcementService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="LAYER-008-POLICY",
            layer_name="Deterministic Policy Enforcement",
            layer_level=WardenLayer.LAYER_8_POLICY_ENGINE,
            is_enabled=is_enabled,
        )
        self.policy_service = policy_service or PolicyEnforcementService()

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Evaluate deterministic policy and return a standardized WardenEvent."""
        self.validate_input(input_data)

        req = EvaluatePolicyRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            identity=input_data.data.get("identity"),
            intent=input_data.data.get("intent"),
            action=input_data.data.get("action", {}),
            provenance=input_data.data.get("provenance"),
            semantic=input_data.data.get("semantic"),
            behavior=input_data.data.get("behavior"),
            judge=input_data.data.get("judge"),
            context=input_data.metadata,
        )

        result, event = self.policy_service.evaluate_policy(req)
        return event
