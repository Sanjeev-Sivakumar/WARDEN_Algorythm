"""API integration tests for /identity/authorize endpoint."""

from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.models.identity import AgentStatus
from app.api.routes import get_shared_registry


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_registry():
    """Reset shared registry between API tests."""
    registry = get_shared_registry()
    registry.clear()
    # Re-seed default agents
    from app.services.registry import InMemoryAgentRegistry
    fresh = InMemoryAgentRegistry(seed_defaults=True)
    for agent in fresh.list_agents():
        registry.register_agent(agent)


def test_api_valid_authorization(client):
    """API Test 1: Valid agent with permitted action."""
    payload = {
        "agent_id": "PROCUREMENT-001",
        "action_type": "CREATE_PAYMENT",
        "parameters": {
            "amount": 5000,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
        },
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["authenticated"] is True
    assert data["authorized"] is True
    assert data["reason"] == "ACTION_AUTHORIZED"
    assert data["checked_permission"] == "CREATE_PAYMENT"


def test_api_unknown_agent(client):
    """API Test 2: Unknown agent authorization attempt."""
    payload = {
        "agent_id": "UNKNOWN-001",
        "action_type": "CREATE_PAYMENT",
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["agent_id"] == "UNKNOWN-001"
    assert data["authenticated"] is False
    assert data["authorized"] is False
    assert data["reason"] == "UNKNOWN_AGENT"


def test_api_unauthorized_action(client):
    """API Test 3: Valid agent attempting unauthorized action."""
    payload = {
        "agent_id": "SUPPORT-001",
        "action_type": "CREATE_PAYMENT",
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["agent_id"] == "SUPPORT-001"
    assert data["authenticated"] is True
    assert data["authorized"] is False
    assert data["reason"] == "ACTION_NOT_PERMITTED"


def test_api_suspended_agent(client):
    """API Test 4: Suspended agent authorization attempt."""
    registry = get_shared_registry()
    registry.update_status("PROCUREMENT-001", AgentStatus.SUSPENDED)

    payload = {
        "agent_id": "PROCUREMENT-001",
        "action_type": "CREATE_PAYMENT",
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["agent_id"] == "PROCUREMENT-001"
    assert data["authenticated"] is True
    assert data["authorized"] is False
    assert data["reason"] == "AGENT_SUSPENDED"


def test_api_invalid_request_body(client):
    """API Test 5: Invalid schema type returns 422 Unprocessable Entity."""
    payload = {
        "agent_id": "PROCUREMENT-001",
        "action_type": "CREATE_PAYMENT",
        "parameters": "invalid_string_not_a_dict",
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 422


def test_api_empty_fields_denial(client):
    """API Test 6: Empty fields return structured 200 response with denial reason."""
    payload = {
        "agent_id": "",
        "action_type": "CREATE_PAYMENT",
    }
    response = client.post("/identity/authorize", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["authorized"] is False
    assert data["reason"] == "INVALID_REQUEST"
