"""Unit and functional tests for WARDEN Layer 3: Provenance & Causal Lineage."""

import pytest
from app.core.exceptions import WardenValidationError
from app.interfaces.layer import LayerInput
from app.layers.provenance import ProvenanceLayer
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import (
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    CreateRelationshipRequest,
    LineageNode,
    NodeType,
    ProvenanceRecord,
    SourceType,
)
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.lineage_graph import InMemoryLineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import InMemoryProvenanceStore
from app.services.registry import InMemoryAgentRegistry


@pytest.fixture
def agent_registry() -> InMemoryAgentRegistry:
    return InMemoryAgentRegistry(seed_defaults=True)


@pytest.fixture
def intent_registry() -> InMemoryIntentRegistry:
    return InMemoryIntentRegistry(seed_defaults=True)


@pytest.fixture
def provenance_store() -> InMemoryProvenanceStore:
    return InMemoryProvenanceStore()


@pytest.fixture
def lineage_graph() -> InMemoryLineageGraph:
    return InMemoryLineageGraph()


@pytest.fixture
def service(
    provenance_store, lineage_graph, agent_registry, intent_registry
) -> ProvenanceLineageService:
    return ProvenanceLineageService(
        provenance_store=provenance_store,
        lineage_graph=lineage_graph,
        agent_registry=agent_registry,
        intent_registry=intent_registry,
    )


@pytest.fixture
def layer(
    provenance_store, lineage_graph, agent_registry, intent_registry
) -> ProvenanceLayer:
    return ProvenanceLayer(
        provenance_store=provenance_store,
        lineage_graph=lineage_graph,
        agent_registry=agent_registry,
        intent_registry=intent_registry,
    )


# ============================================================================
# REQUIRED TEST CASES (Section 24)
# ============================================================================


def test_1_create_provenance(service):
    """Test 1: Create provenance record."""
    req = CreateProvenanceRequest(
        provenance_id="PROV-001",
        source_type=SourceType.DOCUMENT,
        source_id="INV-12345",
        source_uri="internal://invoice/INV-12345",
        source_hash="hash-abc-123",
        origin="invoice_system",
        metadata={"vendor": "ABC_SUPPLIERS"},
    )
    rec, event = service.record_provenance(req)

    assert rec.provenance_id == "PROV-001"
    assert rec.source_type == SourceType.DOCUMENT
    assert rec.source_id == "INV-12345"
    assert rec.origin == "invoice_system"
    assert rec.metadata["vendor"] == "ABC_SUPPLIERS"


def test_2_retrieve_provenance(service):
    """Test 2: Retrieve provenance and verify data matches."""
    req = CreateProvenanceRequest(
        provenance_id="PROV-RETRIEVE-001",
        source_type=SourceType.API_REQUEST,
        source_id="API-999",
        origin="gateway",
    )
    created, _ = service.record_provenance(req)

    retrieved = service.get_provenance("PROV-RETRIEVE-001")
    assert retrieved is not None
    assert retrieved.provenance_id == created.provenance_id
    assert retrieved.source_type == created.source_type
    assert retrieved.source_id == created.source_id


def test_3_create_root_lineage_node(service):
    """Test 3: Create root lineage node (no parents)."""
    req = CreateLineageNodeRequest(
        node_id="NODE-ROOT-001",
        transaction_id="TX-1001",
        agent_id="PROCUREMENT-001",
        node_type=NodeType.INPUT,
        metadata={"description": "Invoice received"},
    )
    node, _ = service.create_lineage_node(req)

    assert node.node_id == "NODE-ROOT-001"
    assert node.transaction_id == "TX-1001"
    assert node.node_type == NodeType.INPUT
    assert len(node.parent_node_ids) == 0


def test_4_create_child_node(service):
    """Test 4: Create child node linking to parent."""
    # Create parent
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-P",
            transaction_id="TX-1001",
            agent_id="PROCUREMENT-001",
            node_type=NodeType.INPUT,
        )
    )
    # Create child
    child, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-C",
            transaction_id="TX-1001",
            agent_id="PROCUREMENT-001",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["NODE-P"],
        )
    )

    assert child.node_id == "NODE-C"
    assert "NODE-P" in child.parent_node_ids


def test_5_create_parent_child_relationship(service):
    """Test 5: Create relationship between existing nodes."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-A",
            transaction_id="TX-1001",
            agent_id="PROCUREMENT-001",
            node_type=NodeType.INPUT,
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-B",
            transaction_id="TX-1001",
            agent_id="PROCUREMENT-001",
            node_type=NodeType.OBSERVATION,
        )
    )

    service.add_relationship(
        CreateRelationshipRequest(parent_node_id="NODE-A", child_node_id="NODE-B")
    )

    node_a = service.lineage_graph.get_node("NODE-A")
    node_b = service.lineage_graph.get_node("NODE-B")

    assert "NODE-B" in node_a.child_node_ids
    assert "NODE-A" in node_b.parent_node_ids


def test_6_retrieve_parents(service):
    """Test 6: Retrieve immediate parents."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="PARENT-1",
            transaction_id="TX-1",
            agent_id="AGENT-1",
            node_type=NodeType.INPUT,
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="CHILD-1",
            transaction_id="TX-1",
            agent_id="AGENT-1",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["PARENT-1"],
        )
    )

    parents = service.lineage_graph.get_parents("CHILD-1")
    assert len(parents) == 1
    assert parents[0].node_id == "PARENT-1"


def test_7_retrieve_children(service):
    """Test 7: Retrieve immediate children."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="PARENT-2",
            transaction_id="TX-2",
            agent_id="AGENT-2",
            node_type=NodeType.INPUT,
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="CHILD-2",
            transaction_id="TX-2",
            agent_id="AGENT-2",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["PARENT-2"],
        )
    )

    children = service.lineage_graph.get_children("PARENT-2")
    assert len(children) == 1
    assert children[0].node_id == "CHILD-2"


def test_8_retrieve_ancestors(service):
    """Test 8: Retrieve all transitive ancestors (A -> B -> C -> D)."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-A", transaction_id="TX-3", agent_id="AG", node_type=NodeType.INPUT
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-B",
            transaction_id="TX-3",
            agent_id="AG",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["N-A"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-C",
            transaction_id="TX-3",
            agent_id="AG",
            node_type=NodeType.TRANSFORMATION,
            parent_node_ids=["N-B"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-D",
            transaction_id="TX-3",
            agent_id="AG",
            node_type=NodeType.ACTION_REQUEST,
            parent_node_ids=["N-C"],
        )
    )

    ancestors = service.lineage_graph.get_ancestors("N-D")
    ancestor_ids = [a.node_id for a in ancestors]
    assert "N-A" in ancestor_ids
    assert "N-B" in ancestor_ids
    assert "N-C" in ancestor_ids
    assert "N-D" not in ancestor_ids


def test_9_retrieve_descendants(service):
    """Test 9: Retrieve all transitive descendants (A -> B -> C)."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-X", transaction_id="TX-4", agent_id="AG", node_type=NodeType.INPUT
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-Y",
            transaction_id="TX-4",
            agent_id="AG",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["N-X"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="N-Z",
            transaction_id="TX-4",
            agent_id="AG",
            node_type=NodeType.ACTION_REQUEST,
            parent_node_ids=["N-Y"],
        )
    )

    descendants = service.lineage_graph.get_descendants("N-X")
    descendant_ids = [d.node_id for d in descendants]
    assert "N-Y" in descendant_ids
    assert "N-Z" in descendant_ids
    assert "N-X" not in descendant_ids


def test_10_retrieve_action_lineage(service):
    """Test 10: Retrieve complete causal lineage leading to an action node."""
    # Provenance record
    service.record_provenance(
        CreateProvenanceRequest(
            provenance_id="PROV-ACT",
            source_type=SourceType.DOCUMENT,
            source_id="INV-001",
        )
    )
    # Lineage chain
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="ACT-1",
            transaction_id="TX-ACT",
            agent_id="AG",
            node_type=NodeType.INPUT,
            provenance_references=["PROV-ACT"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="ACT-2",
            transaction_id="TX-ACT",
            agent_id="AG",
            node_type=NodeType.AGENT_DECISION,
            parent_node_ids=["ACT-1"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="ACT-3",
            transaction_id="TX-ACT",
            agent_id="AG",
            node_type=NodeType.ACTION_REQUEST,
            parent_node_ids=["ACT-2"],
        )
    )

    res = service.get_action_lineage("ACT-3")
    assert res.action_node_id == "ACT-3"
    assert res.transaction_id == "TX-ACT"
    chain_ids = [n.node_id for n in res.causal_chain]
    assert chain_ids == ["ACT-1", "ACT-2", "ACT-3"]
    assert len(res.provenance_records) == 1
    assert res.provenance_records[0].provenance_id == "PROV-ACT"


def test_11_self_reference_rejection(service):
    """Test 11: Self-reference (A -> A) must be rejected."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-SELF",
            transaction_id="TX-SELF",
            agent_id="AG",
            node_type=NodeType.INPUT,
        )
    )
    with pytest.raises(WardenValidationError) as exc_info:
        service.add_relationship(
            CreateRelationshipRequest(
                parent_node_id="NODE-SELF", child_node_id="NODE-SELF"
            )
        )
    assert "Self-referencing relationship rejected" in str(exc_info.value)


def test_12_cycle_detection(service):
    """Test 12: Cycle detection (A -> B -> C -> A) must be rejected."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="C-A", transaction_id="TX-CYC", agent_id="AG", node_type=NodeType.INPUT
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="C-B",
            transaction_id="TX-CYC",
            agent_id="AG",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["C-A"],
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="C-C",
            transaction_id="TX-CYC",
            agent_id="AG",
            node_type=NodeType.TRANSFORMATION,
            parent_node_ids=["C-B"],
        )
    )

    # Attempting to add edge C-C -> C-A (which creates cycle A -> B -> C -> A)
    with pytest.raises(WardenValidationError) as exc_info:
        service.add_relationship(
            CreateRelationshipRequest(parent_node_id="C-C", child_node_id="C-A")
        )
    assert "Cycle detected" in str(exc_info.value)


def test_13_unknown_parent_rejection(service):
    """Test 13: Declaring an unknown parent must be rejected."""
    with pytest.raises(WardenValidationError) as exc_info:
        service.create_lineage_node(
            CreateLineageNodeRequest(
                node_id="NODE-ORPHAN",
                transaction_id="TX-ORPHAN",
                agent_id="AG",
                node_type=NodeType.OBSERVATION,
                parent_node_ids=["NON_EXISTENT_PARENT"],
            )
        )
    assert "Declared parent node 'NON_EXISTENT_PARENT' does not exist" in str(
        exc_info.value
    )


def test_14_unknown_provenance_rejection(service):
    """Test 14: Referencing an unknown provenance record must be rejected."""
    with pytest.raises(WardenValidationError) as exc_info:
        service.create_lineage_node(
            CreateLineageNodeRequest(
                node_id="NODE-BAD-PROV",
                transaction_id="TX-PROV",
                agent_id="AG",
                node_type=NodeType.INPUT,
                provenance_references=["PROV-UNKNOWN-999"],
            )
        )
    assert "Unknown provenance reference: 'PROV-UNKNOWN-999'" in str(exc_info.value)


def test_15_duplicate_relationship_handling(service):
    """Test 15: Duplicate relationship is handled safely and idempotently."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="DUP-A", transaction_id="TX-DUP", agent_id="AG", node_type=NodeType.INPUT
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="DUP-B",
            transaction_id="TX-DUP",
            agent_id="AG",
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["DUP-A"],
        )
    )

    # Add duplicate relationship again
    service.add_relationship(
        CreateRelationshipRequest(parent_node_id="DUP-A", child_node_id="DUP-B")
    )

    node_b = service.lineage_graph.get_node("DUP-B")
    # Verify no duplicate parent IDs
    assert node_b.parent_node_ids == ["DUP-A"]


def test_16_transaction_isolation(service):
    """Test 16: Nodes belonging to TX-1001 must not appear in TX-2001 lineage."""
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="TX1-N1",
            transaction_id="TX-1001",
            agent_id="AG-1",
            node_type=NodeType.INPUT,
        )
    )
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="TX2-N1",
            transaction_id="TX-2001",
            agent_id="AG-2",
            node_type=NodeType.INPUT,
        )
    )

    tx1_graph = service.get_transaction_lineage("TX-1001")
    tx2_graph = service.get_transaction_lineage("TX-2001")

    tx1_node_ids = [n.node_id for n in tx1_graph.nodes]
    tx2_node_ids = [n.node_id for n in tx2_graph.nodes]

    assert "TX1-N1" in tx1_node_ids
    assert "TX2-N1" not in tx1_node_ids

    assert "TX2-N1" in tx2_node_ids
    assert "TX1-N1" not in tx2_node_ids


def test_17_event_generation(service):
    """Test 17: Verify provenance and lineage operations generate WARDEN security events."""
    # Provenance event
    _, prov_event = service.record_provenance(
        CreateProvenanceRequest(
            provenance_id="PROV-EVT",
            source_type=SourceType.DOCUMENT,
            source_id="INV-99",
        )
    )
    assert isinstance(prov_event, WardenEvent)
    assert prov_event.layer == WardenLayer.LAYER_3_PROVENANCE
    assert prov_event.event_type == EventType.PROVENANCE_RECORDED

    # Lineage node event
    _, node_event = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-EVT",
            transaction_id="TX-EVT",
            agent_id="AG",
            node_type=NodeType.INPUT,
            provenance_references=["PROV-EVT"],
        )
    )
    assert isinstance(node_event, WardenEvent)
    assert node_event.layer == WardenLayer.LAYER_3_PROVENANCE
    assert node_event.event_type == EventType.LINEAGE_NODE_CREATED

    # Lineage relationship event
    service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-EVT-2",
            transaction_id="TX-EVT",
            agent_id="AG",
            node_type=NodeType.OBSERVATION,
        )
    )
    _, rel_event = service.add_relationship(
        CreateRelationshipRequest(parent_node_id="NODE-EVT", child_node_id="NODE-EVT-2")
    )
    assert isinstance(rel_event, WardenEvent)
    assert rel_event.layer == WardenLayer.LAYER_3_PROVENANCE
    assert rel_event.event_type == EventType.LINEAGE_RELATIONSHIP_CREATED


def test_18_provenance_layer_contract(layer):
    """Test 18: Verify ProvenanceLayer BaseLayer contract execution."""
    input_data = LayerInput(
        transaction_id="TX-LAYER-TEST",
        agent_id="PROCUREMENT-001",
        data={
            "node_type": "ACTION_REQUEST",
            "node_id": "NODE-LAYER-100",
        },
    )

    event = layer.process(input_data)
    assert isinstance(event, WardenEvent)
    assert event.layer == WardenLayer.LAYER_3_PROVENANCE
    assert event.event_type == EventType.PROVENANCE_RECORDED
    assert event.status == EventStatus.SUCCESS
    assert event.payload["node_id"] == "NODE-LAYER-100"
