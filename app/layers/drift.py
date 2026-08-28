"""Layer 5: Semantic Intent Drift Detection Layer implementation conforming to BaseLayer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.drift import AnalyzeDriftRequest, SemanticThresholds
from app.models.events import WardenEvent, WardenLayer
from app.models.identity import Action
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.drift_service import SemanticDriftService
from app.services.drift.embedding_service import IEmbeddingService
from app.services.intent_registry import IIntentRegistry
from app.services.provenance_service import ProvenanceLineageService
from app.services.registry import IAgentRegistry


class SemanticDriftLayer(BaseLayer):
    """Layer 5: Neural Semantic Intent Drift Pre-filter and Triage Layer."""

    def __init__(
        self,
        agent_registry: Optional[IAgentRegistry] = None,
        intent_registry: Optional[IIntentRegistry] = None,
        embedding_service: Optional[IEmbeddingService] = None,
        embedding_cache: Optional[IntentEmbeddingCache] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="layer_5_intent_drift",
            layer_name="Semantic Intent Drift Detection Layer",
            layer_level=WardenLayer.LAYER_5_INTENT_DRIFT,
            is_enabled=is_enabled,
        )
        self.service = SemanticDriftService(
            agent_registry=agent_registry,
            intent_registry=intent_registry,
            embedding_service=embedding_service,
            embedding_cache=embedding_cache,
            provenance_service=provenance_service,
        )

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Evaluate semantic drift between proposed action and declared Intent DNA."""
        self.validate_input(input_data)

        action_data = input_data.data.get("action")
        if isinstance(action_data, dict):
            action = Action(**action_data)
        elif isinstance(action_data, Action):
            action = action_data
        else:
            action = Action(
                action_type=input_data.data.get("action_type", "UNKNOWN"),
                parameters=input_data.data.get("parameters", {}),
            )

        thresholds_data = input_data.data.get("thresholds")
        thresholds = (
            SemanticThresholds(**thresholds_data) if thresholds_data else None
        )

        request = AnalyzeDriftRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            action=action,
            intent_id=input_data.data.get("intent_id"),
            intent_version=input_data.data.get("intent_version"),
            thresholds=thresholds,
            metadata=input_data.metadata,
        )

        _, event = self.service.analyze_drift(request)
        return event
