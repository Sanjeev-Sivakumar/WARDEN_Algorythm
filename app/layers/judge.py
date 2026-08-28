"""Layer 7: Contextual LLM Security Judge Layer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import WardenEvent, WardenLayer
from app.models.judge import JudgeRequest
from app.services.judge.judge_service import LLMJudgeService


class LLMJudgeLayer(BaseLayer):
    """Layer 7: Contextual LLM Judge synthesizing multi-layer governance evidence."""

    def __init__(
        self,
        judge_service: Optional[LLMJudgeService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="LAYER-007-LLM-JUDGE",
            layer_name="Contextual Security Judge",
            layer_level=WardenLayer.LAYER_7_LLM_JUDGE,
            is_enabled=is_enabled,
        )
        self.judge_service = judge_service or LLMJudgeService()

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Evaluate contextual evidence and return a standardized WardenEvent."""
        self.validate_input(input_data)

        req = JudgeRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            intent=input_data.data.get("intent"),
            action=input_data.data.get("action", {}),
            identity_evidence=input_data.data.get("identity_evidence"),
            provenance_evidence=input_data.data.get("provenance_evidence"),
            semantic_evidence=input_data.data.get("semantic_evidence"),
            behavioral_evidence=input_data.data.get("behavioral_evidence"),
            contextual_metadata=input_data.metadata,
        )

        result, event = self.judge_service.evaluate_context(req)
        return event
