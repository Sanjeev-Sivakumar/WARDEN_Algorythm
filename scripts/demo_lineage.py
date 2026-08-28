"""Demonstration script for WARDEN Layer 3: Provenance & Causal Lineage."""

import os
import sys

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.provenance import (
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    NodeType,
    SourceType,
)
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.lineage_graph import InMemoryLineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import InMemoryProvenanceStore
from app.services.registry import InMemoryAgentRegistry


def run_demonstration():
    print("============================================================")
    print("WARDEN — Layer 3: Provenance & Causal Lineage Demonstration")
    print("============================================================\n")

    # Initialize services
    agent_reg = InMemoryAgentRegistry(seed_defaults=True)
    intent_reg = InMemoryIntentRegistry(seed_defaults=True)
    prov_store = InMemoryProvenanceStore()
    lineage_graph = InMemoryLineageGraph()

    service = ProvenanceLineageService(
        provenance_store=prov_store,
        lineage_graph=lineage_graph,
        agent_registry=agent_reg,
        intent_registry=intent_reg,
    )

    tx_id = "TX-1001"
    agent_id = "PROCUREMENT-001"

    # Step 1: Record Provenance Source
    print("1. Recording Provenance Source (Invoice Document)...")
    prov_req = CreateProvenanceRequest(
        provenance_id="PROV-001",
        source_type=SourceType.DOCUMENT,
        source_id="INV-12345",
        source_uri="internal://invoice/INV-12345.pdf",
        source_hash="sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        origin="invoice_system",
        metadata={"vendor": "ABC_SUPPLIERS", "total_amount": 5000},
    )
    prov_rec, prov_event = service.record_provenance(prov_req)
    print(f"   Provenance Created: {prov_rec.provenance_id} ({prov_rec.source_type}) from {prov_rec.origin}\n")

    # Step 2: Build Causal DAG Nodes
    print("2. Constructing Causal Lineage Nodes for Transaction TX-1001...")

    # Node 1: INPUT
    n1, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-001",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.INPUT,
            provenance_references=["PROV-001"],
            metadata={"description": "Invoice received"},
        )
    )

    # Node 2: OBSERVATION (parent NODE-001)
    n2, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-002",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.OBSERVATION,
            parent_node_ids=["NODE-001"],
            metadata={"description": "Invoice information extracted"},
        )
    )

    # Node 3: TRANSFORMATION (parent NODE-002)
    n3, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-003",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.TRANSFORMATION,
            parent_node_ids=["NODE-002"],
            metadata={"description": "Payment amount normalized"},
        )
    )

    # Node 4: AGENT_DECISION (parent NODE-003, referencing Layer 2 Intent DNA)
    n4, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-004",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.AGENT_DECISION,
            parent_node_ids=["NODE-003"],
            intent_id="INTENT-PROCUREMENT-001",
            metadata={"description": "Agent decides to create payment"},
        )
    )

    # Node 5: SECURITY_CHECK (parent NODE-004, Layer 1 Identity Check)
    n5, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-005",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.SECURITY_CHECK,
            parent_node_ids=["NODE-004"],
            metadata={"description": "Identity authorization passed"},
        )
    )

    # Node 6: ACTION_REQUEST (parent NODE-005)
    n6, _ = service.create_lineage_node(
        CreateLineageNodeRequest(
            node_id="NODE-006",
            transaction_id=tx_id,
            agent_id=agent_id,
            node_type=NodeType.ACTION_REQUEST,
            parent_node_ids=["NODE-005"],
            metadata={"description": "CREATE_PAYMENT"},
        )
    )

    print("   Created 6 causal nodes: NODE-001 -> ... -> NODE-006\n")

    # Step 3: Reconstruct Action Lineage
    print("3. Reconstructing Causal Lineage leading to action NODE-006...")
    action_lineage = service.get_action_lineage("NODE-006")

    print("\n------------------------------------------------------------")
    print(f"WARDEN CAUSAL LINEAGE — {tx_id}")
    print("------------------------------------------------------------")

    for i, node in enumerate(action_lineage.causal_chain):
        indent = "    " * i
        arrow = "\\-- " if i > 0 else ""
        prov_tag = f" (Provenance: {', '.join(node.provenance_references)})" if node.provenance_references else ""
        intent_tag = f" (Intent: {node.intent_id} v{node.intent_version})" if node.intent_id else ""
        desc = node.metadata.get("description", "")
        node_type_str = node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)
        print(f"{indent}{arrow}[{node_type_str}] {desc}{prov_tag}{intent_tag}")
        if i < len(action_lineage.causal_chain) - 1:
            print(f"{indent}    |")

    print("\nReferenced Provenance Artifacts:")
    for prov in action_lineage.provenance_records:
        print(f"  - {prov.provenance_id}: {prov.source_type} ({prov.source_id}) origin={prov.origin}")

    print("\n============================================================")
    print("Demonstration Complete: Causal Lineage successfully verified!")
    print("============================================================\n")


if __name__ == "__main__":
    run_demonstration()
