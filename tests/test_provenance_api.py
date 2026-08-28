"""API integration tests for Layer 3: Provenance & Causal Lineage endpoints."""

from fastapi.testclient import TestClient
import pytest
from app.api.routes import (
    get_shared_intent_registry,
    get_shared_lineage_graph,
    get_shared_provenance_store,
    get_shared_registry,
)
from app.main import app


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_stores():
    """Reset shared stores between API tests."""
    get_shared_provenance_store().clear()
    get_shared_lineage_graph().clear()


def test_api_record_and_get_provenance(client):
    """API Test 1: Record and retrieve provenance record."""
    payload = {
        "source_type": "DOCUMENT",
        "source_id": "INV-555",
        "source_uri": "internal://docs/INV-555.pdf",
        "origin": "billing_system",
        "provenance_id": "PROV-API-001",
    }
    post_res = client.post("/provenance", json=payload)
    assert post_res.status_code == 201
    assert post_res.json()["provenance_id"] == "PROV-API-001"

    get_res = client.get("/provenance/PROV-API-001")
    assert get_res.status_code == 200
    assert get_res.json()["source_id"] == "INV-555"


def test_api_create_lineage_nodes_and_relationships(client):
    """API Test 2: Create nodes and relationships via API."""
    # Provenance
    client.post(
        "/provenance",
        json={"source_type": "DOCUMENT", "provenance_id": "PROV-API-002"},
    )

    # Node 1
    n1_res = client.post(
        "/lineage/nodes",
        json={
            "node_id": "NODE-API-1",
            "transaction_id": "TX-API-100",
            "agent_id": "PROCUREMENT-001",
            "node_type": "INPUT",
            "provenance_references": ["PROV-API-002"],
        },
    )
    assert n1_res.status_code == 201

    # Node 2
    n2_res = client.post(
        "/lineage/nodes",
        json={
            "node_id": "NODE-API-2",
            "transaction_id": "TX-API-100",
            "agent_id": "PROCUREMENT-001",
            "node_type": "ACTION_REQUEST",
            "parent_node_ids": ["NODE-API-1"],
        },
    )
    assert n2_res.status_code == 201

    # Get transaction lineage
    tx_res = client.get("/lineage/TX-API-100")
    assert tx_res.status_code == 200
    tx_data = tx_res.json()
    assert tx_data["total_nodes"] == 2
    assert "NODE-API-1" in tx_data["root_node_ids"]
    assert "NODE-API-2" in tx_data["leaf_node_ids"]

    # Get action lineage
    act_res = client.get("/lineage/action/NODE-API-2")
    assert act_res.status_code == 200
    act_data = act_res.json()
    assert len(act_data["causal_chain"]) == 2
    assert len(act_data["provenance_records"]) == 1
    assert act_data["provenance_records"][0]["provenance_id"] == "PROV-API-002"


def test_api_cycle_rejection(client):
    """API Test 3: Relationship cycle rejection returns 422."""
    client.post(
        "/lineage/nodes",
        json={
            "node_id": "CYC-1",
            "transaction_id": "TX-CYC",
            "agent_id": "AG",
            "node_type": "INPUT",
        },
    )
    client.post(
        "/lineage/nodes",
        json={
            "node_id": "CYC-2",
            "transaction_id": "TX-CYC",
            "agent_id": "AG",
            "node_type": "OBSERVATION",
            "parent_node_ids": ["CYC-1"],
        },
    )

    # Attempt to link CYC-2 -> CYC-1 (Cycle)
    res = client.post(
        "/lineage/relationships",
        json={"parent_node_id": "CYC-2", "child_node_id": "CYC-1"},
    )
    assert res.status_code == 422
    assert "Cycle detected" in res.json()["detail"]


def test_api_unknown_provenance_rejection(client):
    """API Test 4: Unknown provenance reference returns 422."""
    res = client.post(
        "/lineage/nodes",
        json={
            "node_id": "NODE-BAD",
            "transaction_id": "TX-BAD",
            "agent_id": "AG",
            "node_type": "INPUT",
            "provenance_references": ["UNKNOWN-PROV-ID"],
        },
    )
    assert res.status_code == 422
    assert "Unknown provenance reference" in res.json()["detail"]
