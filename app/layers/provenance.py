"""Layer 3: Provenance & Causal Lineage Layer implementation conforming to BaseLayer."""

from typing import Optional
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import CreateLineageNodeRequest
from app.services.intent_registry import IIntentRegistry
from app.services.lineage_graph import ILineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import IProvenanceStore
from app.services.registry import IAgentRegistry


class ProvenanceLayer(BaseLayer):
    """Layer 3: Provenance Tracking and Causal DAG Lineage Reconstruction."""

    def __init__(
        self,
        provenance_store: Optional[IProvenanceStore] = None,
        lineage_graph: Optional[ILineageGraph] = None,
        agent_registry: Optional[IAgentRegistry] = None,
        intent_registry: Optional[IIntentRegistry] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="layer_3_provenance",
            layer_name="Provenance & Causal Lineage Layer",
            layer_level=WardenLayer.LAYER_3_PROVENANCE,
            is_enabled=is_enabled,
        )
        self.service = ProvenanceLineageService(
            provenance_store=provenance_store,
            lineage_graph=lineage_graph,
            agent_registry=agent_registry,
            intent_registry=intent_registry,
        )

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process input data, record/correlate lineage node, and produce WARDEN event."""
        self.validate_input(input_data)

        node_type = input_data.data.get("node_type", "ACTION_REQUEST")
        parent_node_ids = input_data.data.get("parent_node_ids", [])
        provenance_refs = input_data.data.get("provenance_references", [])
        node_id = input_data.data.get("node_id")

        request = CreateLineageNodeRequest(
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            node_type=node_type,
            node_id=node_id,
            parent_node_ids=parent_node_ids,
            provenance_references=provenance_refs,
            metadata=input_data.metadata,
        )

        node, _ = self.service.create_lineage_node(request)

        return self.create_event(
            input_data=input_data,
            event_type=EventType.PROVENANCE_RECORDED,
            status=EventStatus.SUCCESS,
            payload={
                "node_id": node.node_id,
                "transaction_id": node.transaction_id,
                "node_type": str(node.node_type),
                "parents": node.parent_node_ids,
                "provenance_references": node.provenance_references,
            },
            metadata={
                "lineage_node_id": node.node_id,
                "transaction_id": node.transaction_id,
            },
        )
