"""API integration tests for Layer 2: Intent DNA endpoints."""

from fastapi.testclient import TestClient
import pytest
from app.api.routes import get_shared_intent_registry, get_shared_registry
from app.main import app
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.registry import InMemoryAgentRegistry


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_registries():
    """Reset shared registries between API tests."""
    agent_reg = get_shared_registry()
    agent_reg.clear()
    fresh_agent_reg = InMemoryAgentRegistry(seed_defaults=True)
    for agent in fresh_agent_reg.list_agents():
        agent_reg.register_agent(agent)

    intent_reg = get_shared_intent_registry()
    intent_reg.clear()
    fresh_intent_reg = InMemoryIntentRegistry(seed_defaults=True)
    for intent in fresh_intent_reg.list_intents():
        intent_reg.create_intent(intent)


def test_api_create_intent(client):
    """API Test 1: Valid Intent DNA creation."""
    payload = {
        "agent_id": "SUPPORT-001",
        "objective": "Customer support and ticket management",
        "allowed_action_types": ["READ_CUSTOMER", "VIEW_PAYMENT_STATUS"],
        "allowed_resources": ["CUSTOMER_CRM"],
        "intent_id": "INTENT-SUPPORT-NEW",
    }
    response = client.post("/intent", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert data["intent_id"] == "INTENT-SUPPORT-NEW"
    assert data["agent_id"] == "SUPPORT-001"
    assert data["version"] == 1
    assert data["is_active"] is True
    assert data["objective"] == "Customer support and ticket management"


def test_api_create_intent_unknown_agent(client):
    """API Test 2: Reject creating intent for unknown agent."""
    payload = {
        "agent_id": "UNKNOWN-AGENT-999",
        "objective": "Unauthorized objective",
    }
    response = client.post("/intent", json=payload)
    assert response.status_code == 422
    assert "Cannot create Intent DNA for unknown agent" in response.json()["detail"]


def test_api_get_intent_active_and_historical(client):
    """API Test 3: Retrieve active intent and historical version."""
    # Update default procurement intent to version 2
    update_payload = {
        "objective": "Updated procurement objective v2",
        "allowed_action_types": ["READ_INVOICE", "CREATE_PAYMENT", "APPROVE_PAYMENT"],
    }
    put_res = client.put("/intent/INTENT-PROCUREMENT-001", json=update_payload)
    assert put_res.status_code == 200
    assert put_res.json()["version"] == 2

    # Fetch active version (should be v2)
    active_res = client.get("/intent/INTENT-PROCUREMENT-001")
    assert active_res.status_code == 200
    assert active_res.json()["version"] == 2
    assert active_res.json()["objective"] == "Updated procurement objective v2"

    # Fetch historical version 1
    v1_res = client.get("/intent/INTENT-PROCUREMENT-001?version=1")
    assert v1_res.status_code == 200
    assert v1_res.json()["version"] == 1
    assert v1_res.json()["objective"] == "Process approved supplier invoices and generate payments"


def test_api_get_intent_versions(client):
    """API Test 4: Retrieve full version history."""
    # Update to version 2
    client.put(
        "/intent/INTENT-PROCUREMENT-001",
        json={"objective": "Procurement v2"},
    )
    # Update to version 3
    client.put(
        "/intent/INTENT-PROCUREMENT-001",
        json={"objective": "Procurement v3"},
    )

    response = client.get("/intent/INTENT-PROCUREMENT-001/versions")
    assert response.status_code == 200

    versions = response.json()
    assert len(versions) == 3
    assert [v["version"] for v in versions] == [1, 2, 3]


def test_api_get_agent_active_intent(client):
    """API Test 5: Retrieve active intent by agent ID."""
    response = client.get("/agents/PROCUREMENT-001/intent")
    assert response.status_code == 200

    data = response.json()
    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["intent_id"] == "INTENT-PROCUREMENT-001"
    assert data["version"] == 1


def test_api_get_nonexistent_intent_404(client):
    """API Test 6: Requesting nonexistent intent returns 404."""
    response = client.get("/intent/NON_EXISTENT_INTENT")
    assert response.status_code == 404
