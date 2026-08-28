"""Unit and functional tests for WARDEN Layer 2: Intent DNA."""

import pytest
from app.core.exceptions import WardenValidationError
from app.interfaces.layer import LayerInput
from app.layers.intent import IntentDNALayer
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.identity import Agent, AgentStatus
from app.models.intent import (
    CreateIntentRequest,
    IntentConstraints,
    IntentDNA,
    IntentSnapshot,
    UpdateIntentRequest,
)
from app.services.intent import IntentDNAService
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.registry import InMemoryAgentRegistry


@pytest.fixture
def agent_registry() -> InMemoryAgentRegistry:
    """Create agent registry with default seeded agents."""
    return InMemoryAgentRegistry(seed_defaults=True)


@pytest.fixture
def intent_registry() -> InMemoryIntentRegistry:
    """Create clean intent registry with default seeded intents."""
    return InMemoryIntentRegistry(seed_defaults=True)


@pytest.fixture
def intent_service(intent_registry, agent_registry) -> IntentDNAService:
    """Create IntentDNAService instance."""
    return IntentDNAService(
        intent_registry=intent_registry,
        agent_registry=agent_registry,
    )


@pytest.fixture
def intent_layer(intent_registry, agent_registry) -> IntentDNALayer:
    """Create IntentDNALayer instance."""
    return IntentDNALayer(
        intent_registry=intent_registry,
        agent_registry=agent_registry,
    )


# ============================================================================
# REQUIRED TEST CASES (Section 21)
# ============================================================================


def test_1_create_intent_dna(intent_service):
    """Test 1: Create valid Intent DNA."""
    request = CreateIntentRequest(
        agent_id="PROCUREMENT-001",
        objective="Process supplier invoices and issue vendor payments",
        allowed_action_types=["READ_INVOICE", "CREATE_PAYMENT"],
        allowed_resources=["INVOICE_SYSTEM", "PAYMENT_GATEWAY"],
        allowed_counterparties=["APPROVED_SUPPLIERS"],
        constraints={"max_payment_amount": 50000, "currency": "INR"},
        intent_id="CUSTOM-INTENT-001",
    )
    intent, event = intent_service.create_intent(request)

    assert intent.intent_id == "CUSTOM-INTENT-001"
    assert intent.agent_id == "PROCUREMENT-001"
    assert intent.version == 1
    assert intent.is_active is True
    assert intent.objective == "Process supplier invoices and issue vendor payments"
    assert intent.allowed_action_types == ["READ_INVOICE", "CREATE_PAYMENT"]
    assert intent.constraints.max_payment_amount == 50000
    assert intent.constraints.currency == "INR"


def test_2_retrieve_intent(intent_service):
    """Test 2: Create intent and retrieve it, verifying identical data."""
    request = CreateIntentRequest(
        agent_id="FINANCE-001",
        objective="Perform treasury audits and balance reconciliations",
        allowed_action_types=["READ_BALANCE", "VIEW_PAYMENT_STATUS"],
        intent_id="FINANCE-AUDIT-001",
    )
    created, _ = intent_service.create_intent(request)

    retrieved = intent_service.get_intent("FINANCE-AUDIT-001")
    assert retrieved is not None
    assert retrieved.intent_id == created.intent_id
    assert retrieved.objective == created.objective
    assert retrieved.version == created.version
    assert retrieved.agent_id == created.agent_id


def test_3_agent_association(intent_service, agent_registry):
    """Test 3: Create intent for an existing agent, verifying association."""
    # Register a new unique agent
    custom_agent = Agent(
        agent_id="ANALYTICS-001",
        agent_name="Analytics Agent",
        role="analytics",
        status=AgentStatus.ACTIVE,
        permissions={"GENERATE_REPORT"},
    )
    agent_registry.register_agent(custom_agent)

    request = CreateIntentRequest(
        agent_id="ANALYTICS-001",
        objective="Generate weekly executive financial reports",
        allowed_action_types=["GENERATE_REPORT"],
        allowed_resources=["DATA_WAREHOUSE"],
    )
    intent, _ = intent_service.create_intent(request)

    assert intent.agent_id == "ANALYTICS-001"
    active_intent = intent_service.get_active_intent_for_agent("ANALYTICS-001")
    assert active_intent is not None
    assert active_intent.intent_id == intent.intent_id


def test_4_unknown_agent_rejection(intent_service):
    """Test 4: Reject creating an Intent DNA for an unknown/unregistered agent."""
    request = CreateIntentRequest(
        agent_id="UNKNOWN-999",
        objective="Malicious or rogue agent objective",
        allowed_action_types=["DRAIN_WALLET"],
    )
    with pytest.raises(WardenValidationError) as exc_info:
        intent_service.create_intent(request)

    assert "Cannot create Intent DNA for unknown agent 'UNKNOWN-999'" in str(
        exc_info.value
    )


def test_5_empty_objective_validation(intent_service):
    """Test 5: Empty objective must fail validation."""
    request = CreateIntentRequest(
        agent_id="PROCUREMENT-001",
        objective="",
        allowed_action_types=["READ_INVOICE"],
    )
    with pytest.raises(WardenValidationError) as exc_info:
        intent_service.create_intent(request)

    assert "Objective must be provided and non-empty" in str(exc_info.value)


def test_6_versioning_increment(intent_service):
    """Test 6: Create version 1 and update to produce version 2."""
    create_req = CreateIntentRequest(
        agent_id="SUPPORT-001",
        objective="Handle customer inquiries",
        allowed_action_types=["READ_CUSTOMER"],
        intent_id="INTENT-SUPPORT-VTEST",
    )
    v1, _ = intent_service.create_intent(create_req)
    assert v1.version == 1
    assert v1.is_active is True

    update_req = UpdateIntentRequest(
        objective="Handle customer inquiries and verify payment statuses",
        allowed_action_types=["READ_CUSTOMER", "VIEW_PAYMENT_STATUS"],
    )
    v2, update_event = intent_service.update_intent(
        "INTENT-SUPPORT-VTEST", update_req
    )

    assert v2.version == 2
    assert v2.is_active is True
    assert v2.objective == "Handle customer inquiries and verify payment statuses"
    assert v2.allowed_action_types == ["READ_CUSTOMER", "VIEW_PAYMENT_STATUS"]
    assert update_event.event_type == EventType.INTENT_UPDATED


def test_7_historical_version_immutability(intent_service):
    """Test 7: Verify version 1 remains unchanged after version 2 is created."""
    create_req = CreateIntentRequest(
        agent_id="PROCUREMENT-001",
        objective="Process raw material supplier invoices",
        allowed_action_types=["READ_INVOICE"],
        intent_id="INTENT-IMMUTABLE-TEST",
    )
    intent_service.create_intent(create_req)

    # Update to version 2
    update_req = UpdateIntentRequest(
        objective="Process all company vendor invoices and execute automated transfers",
        allowed_action_types=["READ_INVOICE", "CREATE_PAYMENT"],
    )
    intent_service.update_intent("INTENT-IMMUTABLE-TEST", update_req)

    # Fetch historical version 1
    v1_historical = intent_service.get_intent("INTENT-IMMUTABLE-TEST", version=1)
    assert v1_historical is not None
    assert v1_historical.version == 1
    assert v1_historical.objective == "Process raw material supplier invoices"
    assert v1_historical.allowed_action_types == ["READ_INVOICE"]
    assert v1_historical.is_active is False

    # Fetch active version (version 2)
    v2_active = intent_service.get_intent("INTENT-IMMUTABLE-TEST")
    assert v2_active is not None
    assert v2_active.version == 2
    assert v2_active.is_active is True


def test_8_active_intent_retrieval(intent_service):
    """Test 8: Request active intent across multiple versions."""
    create_req = CreateIntentRequest(
        agent_id="FINANCE-001",
        objective="Initial financial monitoring",
        intent_id="INTENT-FINANCE-MULTI",
    )
    intent_service.create_intent(create_req)

    # Increment to version 2
    intent_service.update_intent(
        "INTENT-FINANCE-MULTI",
        UpdateIntentRequest(objective="Updated financial monitoring v2"),
    )
    # Increment to version 3
    intent_service.update_intent(
        "INTENT-FINANCE-MULTI",
        UpdateIntentRequest(objective="Updated financial monitoring v3"),
    )

    active_intent = intent_service.get_active_intent_for_agent("FINANCE-001")
    assert active_intent is not None
    assert active_intent.intent_id == "INTENT-FINANCE-MULTI"
    assert active_intent.version == 3
    assert active_intent.objective == "Updated financial monitoring v3"


def test_9_duplicate_and_invalid_intent_handling(intent_service):
    """Test 9: Verify duplicate intent_id raises error."""
    req1 = CreateIntentRequest(
        agent_id="PROCUREMENT-001",
        objective="First registration",
        intent_id="INTENT-DUPLICATE-CHECK",
    )
    intent_service.create_intent(req1)

    # Attempting to re-create with same intent_id
    with pytest.raises(Exception):
        intent_service.create_intent(req1)


def test_10_event_generation(intent_service):
    """Test 10: Verify creation and update generate standard WARDEN security events."""
    create_req = CreateIntentRequest(
        agent_id="PROCUREMENT-001",
        objective="Audit supplier ledgers",
        intent_id="INTENT-EVENT-TEST",
    )
    _, create_event = intent_service.create_intent(create_req)

    assert isinstance(create_event, WardenEvent)
    assert create_event.layer == WardenLayer.LAYER_2_INTENT_DNA
    assert create_event.event_type == EventType.INTENT_CREATED
    assert create_event.status == EventStatus.SUCCESS
    assert create_event.agent_id == "PROCUREMENT-001"
    assert create_event.payload["intent_id"] == "INTENT-EVENT-TEST"
    assert create_event.payload["version"] == 1

    _, update_event = intent_service.update_intent(
        "INTENT-EVENT-TEST",
        UpdateIntentRequest(objective="Audit supplier ledgers with automated reconciliation"),
    )

    assert isinstance(update_event, WardenEvent)
    assert update_event.layer == WardenLayer.LAYER_2_INTENT_DNA
    assert update_event.event_type == EventType.INTENT_UPDATED
    assert update_event.status == EventStatus.SUCCESS
    assert update_event.payload["version"] == 2
    assert update_event.payload["previous_version"] == 1


# ============================================================================
# LAYER CONTRACT & SNAPSHOT TESTS
# ============================================================================


def test_intent_dna_layer_process(intent_layer):
    """Verify IntentDNALayer BaseLayer contract execution."""
    input_data = LayerInput(
        transaction_id="TX-DNA-100",
        agent_id="PROCUREMENT-001",
        data={"action_type": "CREATE_PAYMENT"},
    )

    event = intent_layer.process(input_data)

    assert isinstance(event, WardenEvent)
    assert event.layer == WardenLayer.LAYER_2_INTENT_DNA
    assert event.event_type == EventType.INTENT_PARSED
    assert event.status == EventStatus.SUCCESS
    assert event.payload["intent_id"] == "INTENT-PROCUREMENT-001"
    assert event.metadata["has_active_intent"] is True


def test_intent_snapshot_generation(intent_service):
    """Verify get_intent_snapshot generates structured snapshot."""
    snapshot = intent_service.get_intent_snapshot("PROCUREMENT-001")

    assert isinstance(snapshot, IntentSnapshot)
    assert snapshot.agent_id == "PROCUREMENT-001"
    assert snapshot.intent_id == "INTENT-PROCUREMENT-001"
    assert snapshot.version == 1
    assert snapshot.retrieved_at is not None
