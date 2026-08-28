"""Provenance and Causal Lineage coordination service for WARDEN Layer 3."""

from datetime import datetime, timezone
from typing import List, Optional, Set, Tuple
import uuid
from app.core.exceptions import WardenValidationError
from app.core.logging import get_logger
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import (
    ActionLineageResponse,
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    CreateRelationshipRequest,
    LineageGraphResponse,
    LineageNode,
    ProvenanceRecord,
)
from app.services.intent_registry import IIntentRegistry, InMemoryIntentRegistry
from app.services.lineage_graph import ILineageGraph, InMemoryLineageGraph
from app.services.provenance_store import IProvenanceStore, InMemoryProvenanceStore
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry

logger = get_logger("provenance_lineage")


class ProvenanceLineageService:
    """Service coordinating provenance artifact tracking and causal DAG lineage reconstruction."""

    def __init__(
        self,
        provenance_store: Optional[IProvenanceStore] = None,
        lineage_graph: Optional[ILineageGraph] = None,
        agent_registry: Optional[IAgentRegistry] = None,
        intent_registry: Optional[IIntentRegistry] = None,
    ) -> None:
        self.provenance_store: IProvenanceStore = (
            provenance_store or InMemoryProvenanceStore()
        )
        self.lineage_graph: ILineageGraph = (
            lineage_graph or InMemoryLineageGraph()
        )
        self.agent_registry: IAgentRegistry = (
            agent_registry or InMemoryAgentRegistry()
        )
        self.intent_registry: IIntentRegistry = (
            intent_registry or InMemoryIntentRegistry()
        )

    def record_provenance(
        self, request: CreateProvenanceRequest
    ) -> Tuple[ProvenanceRecord, WardenEvent]:
        """Record and store a new provenance source artifact."""
        prov_id = (
            request.provenance_id.strip()
            if request.provenance_id and request.provenance_id.strip()
            else f"PROV-{uuid.uuid4().hex[:8].upper()}"
        )

        record = ProvenanceRecord(
            provenance_id=prov_id,
            source_type=request.source_type,
            source_id=request.source_id,
            source_uri=request.source_uri,
            source_hash=request.source_hash,
            source_timestamp=request.source_timestamp,
            origin=request.origin,
            created_at=datetime.now(timezone.utc),
            metadata=request.metadata,
        )

        saved_record = self.provenance_store.create_provenance(record)
        logger.info("Recorded provenance '%s' of type '%s'", prov_id, request.source_type)

        event = WardenEvent.create(
            transaction_id=f"TX-PROV-{uuid.uuid4().hex[:8].upper()}",
            agent_id="SYSTEM",
            layer=WardenLayer.LAYER_3_PROVENANCE,
            event_type=EventType.PROVENANCE_RECORDED,
            status=EventStatus.SUCCESS,
            payload={
                "provenance_id": saved_record.provenance_id,
                "source_type": str(saved_record.source_type),
                "source_id": saved_record.source_id,
                "origin": saved_record.origin,
            },
            metadata={"action": "RECORD_PROVENANCE"},
        )

        return saved_record, event

    def get_provenance(self, provenance_id: str) -> Optional[ProvenanceRecord]:
        """Retrieve a provenance record by ID."""
        return self.provenance_store.get_provenance(provenance_id)

    def create_lineage_node(
        self, request: CreateLineageNodeRequest
    ) -> Tuple[LineageNode, WardenEvent]:
        """Create a new node in the causal lineage DAG."""
        transaction_id = request.transaction_id.strip()
        agent_id = request.agent_id.strip()

        if not transaction_id:
            raise WardenValidationError("Transaction ID must not be empty.")
        if not agent_id:
            raise WardenValidationError("Agent ID must not be empty.")

        # Invariant: Verify all declared provenance references exist
        for prov_id in request.provenance_references:
            if not self.provenance_store.exists(prov_id):
                raise WardenValidationError(
                    f"Unknown provenance reference: '{prov_id}' does not exist."
                )

        # Lookup active Intent DNA version if intent_id provided without version
        intent_version = request.intent_version
        if request.intent_id and intent_version is None:
            active_intent = self.intent_registry.get_intent(request.intent_id)
            if active_intent:
                intent_version = active_intent.version

        node_id = (
            request.node_id.strip()
            if request.node_id and request.node_id.strip()
            else f"NODE-{uuid.uuid4().hex[:8].upper()}"
        )

        node = LineageNode(
            node_id=node_id,
            transaction_id=transaction_id,
            agent_id=agent_id,
            node_type=request.node_type,
            timestamp=datetime.now(timezone.utc),
            parent_node_ids=request.parent_node_ids,
            provenance_references=request.provenance_references,
            input_references=request.input_references,
            output_references=request.output_references,
            intent_id=request.intent_id,
            intent_version=intent_version,
            metadata=request.metadata,
        )

        saved_node = self.lineage_graph.add_node(node)
        logger.info(
            "Created lineage node '%s' (type: %s) for transaction '%s'",
            node_id,
            request.node_type,
            transaction_id,
        )

        event = WardenEvent.create(
            transaction_id=transaction_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_3_PROVENANCE,
            event_type=EventType.LINEAGE_NODE_CREATED,
            status=EventStatus.SUCCESS,
            payload={
                "node_id": saved_node.node_id,
                "node_type": str(saved_node.node_type),
                "parents": saved_node.parent_node_ids,
                "provenance": saved_node.provenance_references,
            },
            metadata={
                "action": "CREATE_LINEAGE_NODE",
                "transaction_id": transaction_id,
            },
        )

        return saved_node, event

    def add_relationship(
        self, request: CreateRelationshipRequest
    ) -> Tuple[None, WardenEvent]:
        """Establish a causal relationship edge in the DAG."""
        self.lineage_graph.add_relationship(
            parent_node_id=request.parent_node_id,
            child_node_id=request.child_node_id,
            relationship_type=request.relationship_type,
        )
        logger.info(
            "Linked causal edge: %s -> %s (%s)",
            request.parent_node_id,
            request.child_node_id,
            request.relationship_type,
        )

        child_node = self.lineage_graph.get_node(request.child_node_id)
        tx_id = child_node.transaction_id if child_node else "UNKNOWN_TX"
        agent_id = child_node.agent_id if child_node else "SYSTEM"

        event = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_3_PROVENANCE,
            event_type=EventType.LINEAGE_RELATIONSHIP_CREATED,
            status=EventStatus.SUCCESS,
            payload={
                "parent_node_id": request.parent_node_id,
                "child_node_id": request.child_node_id,
                "relationship_type": request.relationship_type,
            },
            metadata={"action": "CREATE_RELATIONSHIP"},
        )

        return None, event

    def get_transaction_lineage(self, transaction_id: str) -> LineageGraphResponse:
        """Retrieve the complete graph of nodes for a transaction."""
        nodes = self.lineage_graph.get_transaction_lineage(transaction_id)
        roots = self.lineage_graph.get_root_nodes(transaction_id)
        leaves = self.lineage_graph.get_leaf_nodes(transaction_id)

        return LineageGraphResponse(
            transaction_id=transaction_id,
            nodes=nodes,
            root_node_ids=[r.node_id for r in roots],
            leaf_node_ids=[l.node_id for l in leaves],
            total_nodes=len(nodes),
        )

    def get_action_lineage(self, action_node_id: str) -> ActionLineageResponse:
        """Reconstruct the causal lineage graph leading up to an action."""
        causal_nodes = self.lineage_graph.get_action_lineage(action_node_id)
        target_node = self.lineage_graph.get_node(action_node_id)
        tx_id = target_node.transaction_id if target_node else "UNKNOWN"

        # Collect all referenced provenance records across the causal chain
        prov_ids: Set[str] = set()
        for node in causal_nodes:
            for pid in node.provenance_references:
                prov_ids.add(pid)

        provenance_records = []
        for pid in sorted(list(prov_ids)):
            rec = self.provenance_store.get_provenance(pid)
            if rec:
                provenance_records.append(rec)

        return ActionLineageResponse(
            action_node_id=action_node_id,
            transaction_id=tx_id,
            causal_chain=causal_nodes,
            provenance_records=provenance_records,
        )
