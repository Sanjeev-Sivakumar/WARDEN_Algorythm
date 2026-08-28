"""Unit and functional tests for WARDEN Layer 1: Identity & Authority Gate."""

import pytest
from app.interfaces.layer import LayerInput
from app.layers.identity import IdentityGateLayer
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.identity import (
    Action,
    Agent,
    AgentStatus,
    AuthorizationReason,
    AuthorizationResult,
    AuthorizeRequest,
)
from app.services.identity import IdentityGateService
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry, RegistryError


@pytest.fixture
def clean_registry() -> InMemoryAgentRegistry:
    """Create fresh registry with default seed agents."""
    return InMemoryAgentRegistry(seed_defaults=True)


@pytest.fixture
def identity_service(clean_registry) -> IdentityGateService:
    """Create IdentityGateService with seeded registry."""
    return IdentityGateService(registry=clean_registry)


@pytest.fixture
def identity_layer(clean_registry) -> IdentityGateLayer:
    """Create IdentityGateLayer instance with seeded registry."""
    return IdentityGateLayer(registry=clean_registry)


# ============================================================================
# REQUIRED TEST CASES (Section 14)
# ============================================================================


def test_1_valid_agent_valid_permission(identity_service):
    """Test 1: Valid agent + valid permission (PROCUREMENT-001 -> CREATE_PAYMENT)."""
    request = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="CREATE_PAYMENT",
        parameters={"amount": 5000, "currency": "INR", "counterparty": "ABC_SUPPLIERS"},
    )
    result = identity_service.authorize(request)

    assert result.authenticated is True
    assert result.authorized is True
    assert result.reason == AuthorizationReason.ACTION_AUTHORIZED
    assert result.checked_permission == "CREATE_PAYMENT"
    assert result.agent_status == AgentStatus.ACTIVE


def test_2_unknown_agent(identity_service):
    """Test 2: Unknown agent (UNKNOWN-001 -> CREATE_PAYMENT)."""
    request = AuthorizeRequest(
        agent_id="UNKNOWN-001",
        action_type="CREATE_PAYMENT",
    )
    result = identity_service.authorize(request)

    assert result.authenticated is False
    assert result.authorized is False
    assert result.reason == AuthorizationReason.UNKNOWN_AGENT
    assert result.agent_id == "UNKNOWN-001"


def test_3_valid_agent_unauthorized_action(identity_service):
    """Test 3: Valid agent + unauthorized action (SUPPORT-001 -> CREATE_PAYMENT)."""
    request = AuthorizeRequest(
        agent_id="SUPPORT-001",
        action_type="CREATE_PAYMENT",
    )
    result = identity_service.authorize(request)

    assert result.authenticated is True
    assert result.authorized is False
    assert result.reason == AuthorizationReason.ACTION_NOT_PERMITTED
    assert result.checked_permission == "CREATE_PAYMENT"
    assert result.agent_status == AgentStatus.ACTIVE


def test_4_suspended_agent(identity_service, clean_registry):
    """Test 4: Suspended agent (Suspend PROCUREMENT-001 -> CREATE_PAYMENT)."""
    clean_registry.update_status("PROCUREMENT-001", AgentStatus.SUSPENDED)

    request = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="CREATE_PAYMENT",
    )
    result = identity_service.authorize(request)

    assert result.authenticated is True
    assert result.authorized is False
    assert result.reason == AuthorizationReason.AGENT_SUSPENDED
    assert result.agent_status == AgentStatus.SUSPENDED


def test_5_revoked_agent(identity_service, clean_registry):
    """Test 5: Revoked agent (Revoke PROCUREMENT-001 -> CREATE_PAYMENT)."""
    clean_registry.update_status("PROCUREMENT-001", AgentStatus.REVOKED)

    request = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="CREATE_PAYMENT",
    )
    result = identity_service.authorize(request)

    assert result.authenticated is True
    assert result.authorized is False
    assert result.reason == AuthorizationReason.AGENT_REVOKED
    assert result.agent_status == AgentStatus.REVOKED


def test_6_invalid_action(identity_service):
    """Test 6: Invalid/missing action type."""
    request = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="",
    )
    result = identity_service.authorize(request)

    assert result.authorized is False
    assert result.reason == AuthorizationReason.INVALID_ACTION


def test_7_missing_agent_id(identity_service):
    """Test 7: Missing/empty agent ID produces safe deny-by-default failure."""
    request = AuthorizeRequest(
        agent_id="",
        action_type="CREATE_PAYMENT",
    )
    result = identity_service.authorize(request)

    assert result.authenticated is False
    assert result.authorized is False
    assert result.reason == AuthorizationReason.INVALID_REQUEST


def test_8_permission_boundary(identity_service):
    """Test 8: Verify permission boundary between distinct agents."""
    # SUPPORT agent attempting procurement action
    support_req = AuthorizeRequest(
        agent_id="SUPPORT-001",
        action_type="CREATE_PAYMENT",
    )
    assert identity_service.authorize(support_req).authorized is False

    # PROCUREMENT agent attempting support action
    procurement_req = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="READ_CUSTOMER",
    )
    assert identity_service.authorize(procurement_req).authorized is False

    # But both succeed on their respective permissions
    assert identity_service.authorize(
        AuthorizeRequest(agent_id="SUPPORT-001", action_type="READ_CUSTOMER")
    ).authorized is True
    assert identity_service.authorize(
        AuthorizeRequest(agent_id="PROCUREMENT-001", action_type="CREATE_PAYMENT")
    ).authorized is True


def test_9_registry_failure_deny_by_default():
    """Test 9: Simulate registry failure, ensure fail-closed deny-by-default."""
    class FailingRegistry(IAgentRegistry):
        def register_agent(self, agent):
            raise RuntimeError("Database connection timed out")
        def get_agent(self, agent_id):
            raise RuntimeError("Database connection timed out")
        def exists(self, agent_id):
            raise RuntimeError("Database connection timed out")
        def update_status(self, agent_id, status):
            raise RuntimeError("Database connection timed out")
        def update_permissions(self, agent_id, permissions):
            raise RuntimeError("Database connection timed out")
        def list_agents(self):
            raise RuntimeError("Database connection timed out")
        def clear(self):
            pass

    failing_service = IdentityGateService(registry=FailingRegistry())
    request = AuthorizeRequest(
        agent_id="PROCUREMENT-001",
        action_type="CREATE_PAYMENT",
    )
    result = failing_service.authorize(request)

    assert result.authenticated is False
    assert result.authorized is False
    assert result.reason == AuthorizationReason.REGISTRY_ERROR
    assert "Database connection timed out" in result.metadata["error"]


# ============================================================================
# LAYER CONTRACT INTEGRATION TESTS
# ============================================================================


def test_identity_gate_layer_process_success(identity_layer):
    """Verify IdentityGateLayer produces a valid WardenEvent on authorization."""
    input_data = LayerInput(
        transaction_id="tx-auth-100",
        agent_id="FINANCE-001",
        data={
            "action_type": "APPROVE_PAYMENT",
            "parameters": {"approval_id": "APP-99"},
        },
    )

    event = identity_layer.process(input_data)

    assert isinstance(event, WardenEvent)
    assert event.layer == WardenLayer.LAYER_1_IDENTITY
    assert event.event_type == EventType.IDENTITY_CHECK
    assert event.status == EventStatus.SUCCESS
    assert event.transaction_id == "tx-auth-100"
    assert event.agent_id == "FINANCE-001"
    assert event.payload["authorized"] is True
    assert event.payload["reason"] == AuthorizationReason.ACTION_AUTHORIZED.value


def test_identity_gate_layer_process_denied(identity_layer):
    """Verify IdentityGateLayer produces a DENIED WardenEvent when action is unauthorized."""
    input_data = LayerInput(
        transaction_id="tx-auth-101",
        agent_id="SUPPORT-001",
        data={"action_type": "CREATE_PAYMENT"},
    )

    event = identity_layer.process(input_data)

    assert isinstance(event, WardenEvent)
    assert event.layer == WardenLayer.LAYER_1_IDENTITY
    assert event.event_type == EventType.IDENTITY_CHECK
    assert event.status == EventStatus.DENIED
    assert event.payload["authorized"] is False
    assert event.payload["reason"] == AuthorizationReason.ACTION_NOT_PERMITTED.value


# ============================================================================
# REGISTRY CRUD TESTS
# ============================================================================


def test_registry_crud(clean_registry):
    """Verify in-memory registry operations."""
    new_agent = Agent(
        agent_id="CUSTOM-001",
        agent_name="Custom Agent",
        role="custom",
        permissions={"CUSTOM_OP"},
    )
    clean_registry.register_agent(new_agent)

    assert clean_registry.exists("CUSTOM-001") is True
    retrieved = clean_registry.get_agent("CUSTOM-001")
    assert retrieved.agent_id == "CUSTOM-001"
    assert "CUSTOM_OP" in retrieved.permissions

    clean_registry.update_permissions("CUSTOM-001", ["CUSTOM_OP_2"])
    retrieved2 = clean_registry.get_agent("CUSTOM-001")
    assert "CUSTOM_OP_2" in retrieved2.permissions
    assert "CUSTOM_OP" not in retrieved2.permissions

    clean_registry.update_status("CUSTOM-001", AgentStatus.REVOKED)
    retrieved3 = clean_registry.get_agent("CUSTOM-001")
    assert retrieved3.status == AgentStatus.REVOKED

    with pytest.raises(RegistryError):
        clean_registry.update_status("NON_EXISTENT", AgentStatus.ACTIVE)
