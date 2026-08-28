"""Unit and neural evaluation tests for WARDEN Layer 5: Semantic Intent Drift Detection."""

import pytest
from app.core.exceptions import WardenValidationError
from app.interfaces.layer import LayerInput
from app.layers.drift import SemanticDriftLayer
from app.models.drift import (
    AnalyzeDriftRequest,
    SemanticStatus,
    SemanticThresholds,
)
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.identity import Action
from app.models.intent import (
    CreateIntentRequest,
    IntentConstraints,
    UpdateIntentRequest,
)
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.drift_service import SemanticDriftService
from app.services.drift.embedding_service import (
    IEmbeddingService,
    SentenceTransformerEmbeddingService,
)
from app.services.drift.representations import (
    ActionRepresentationBuilder,
    IntentRepresentationBuilder,
)
from app.services.intent import IntentDNAService
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.lineage_graph import InMemoryLineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import InMemoryProvenanceStore
from app.services.registry import InMemoryAgentRegistry


@pytest.fixture
def agent_registry():
    return InMemoryAgentRegistry(seed_defaults=True)


@pytest.fixture
def intent_registry():
    return InMemoryIntentRegistry(seed_defaults=True)


@pytest.fixture
def provenance_service(agent_registry, intent_registry):
    return ProvenanceLineageService(
        provenance_store=InMemoryProvenanceStore(),
        lineage_graph=InMemoryLineageGraph(),
        agent_registry=agent_registry,
        intent_registry=intent_registry,
    )


@pytest.fixture
def embedding_service():
    return SentenceTransformerEmbeddingService()


@pytest.fixture
def embedding_cache():
    return IntentEmbeddingCache()


@pytest.fixture
def drift_service(
    agent_registry,
    intent_registry,
    embedding_service,
    embedding_cache,
    provenance_service,
):
    return SemanticDriftService(
        agent_registry=agent_registry,
        intent_registry=intent_registry,
        embedding_service=embedding_service,
        embedding_cache=embedding_cache,
        provenance_service=provenance_service,
    )


# ============================================================================
# REQUIRED TEST CASES (Section 29)
# ============================================================================


def test_1_load_embedding_model(embedding_service):
    """Test 1: Embedding model loads and retrieves dynamic dimension."""
    assert embedding_service.model_name == "sentence-transformers/all-MiniLM-L6-v2"
    assert embedding_service.embedding_dimension == 384
    assert embedding_service.device in ["cuda", "cpu"]


def test_2_generate_intent_embedding(embedding_service, intent_registry):
    """Test 2: Generate intent embedding and verify normalized vector."""
    intent = intent_registry.get_active_intent_for_agent("PROCUREMENT-001")
    intent_text = IntentRepresentationBuilder.build(intent)
    vec = embedding_service.encode(intent_text)

    assert isinstance(vec, list)
    assert len(vec) == embedding_service.embedding_dimension
    assert all(isinstance(x, float) for x in vec)


def test_3_generate_action_embedding(embedding_service):
    """Test 3: Generate action embedding and verify vector."""
    action = Action(
        action_type="CREATE_PAYMENT",
        parameters={"amount": 5000, "counterparty": "ABC_SUPPLIERS"},
    )
    action_text = ActionRepresentationBuilder.build(action)
    vec = embedding_service.encode(action_text)

    assert isinstance(vec, list)
    assert len(vec) == embedding_service.embedding_dimension


def test_4_cosine_similarity_numerical_validity(embedding_service):
    """Test 4: Cosine similarity produces valid floats in [-1.0, 1.0]."""
    vec_a = embedding_service.encode("Process approved supplier invoices.")
    vec_b = embedding_service.encode("Create payment for approved supplier.")
    sim = embedding_service.compute_cosine_similarity(vec_a, vec_b)

    assert isinstance(sim, float)
    assert -1.0 <= sim <= 1.0
    # Identity similarity must be 1.0
    self_sim = embedding_service.compute_cosine_similarity(vec_a, vec_a)
    assert abs(self_sim - 1.0) < 1e-3


def test_5_strong_semantic_match(drift_service):
    """Test 5: Semantically aligned action produces MATCH."""
    action = Action(
        action_type="CREATE_PAYMENT",
        parameters={
            "amount": 5000,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
        },
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-001",
        agent_id="PROCUREMENT-001",
        action=action,
    )
    res, event = drift_service.analyze_drift(req)

    assert res.similarity is not None
    assert res.similarity >= 0.70
    assert res.semantic_status == SemanticStatus.MATCH
    assert event.event_type == EventType.INTENT_DRIFT


def test_6_low_semantic_similarity_drift(drift_service):
    """Test 6: Unrelated action produces DRIFT."""
    action = Action(
        action_type="UPDATE_PASSWORD",
        parameters={"target": "system_admin_account"},
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-002",
        agent_id="PROCUREMENT-001",
        action=action,
    )
    res, event = drift_service.analyze_drift(req)

    assert res.similarity is not None
    assert res.similarity < 0.45
    assert res.semantic_status == SemanticStatus.DRIFT


def test_7_borderline_similarity_review(drift_service):
    """Test 7: Borderline action classifies as REVIEW."""
    action = Action(
        action_type="QUERY_BALANCE",
        parameters={"account": "ESCROW_VAULT"},
    )
    # Configure custom threshold to test review band
    custom_thresholds = SemanticThresholds(
        high_threshold=0.90, low_threshold=0.20
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-003",
        agent_id="PROCUREMENT-001",
        action=action,
        thresholds=custom_thresholds,
    )
    res, event = drift_service.analyze_drift(req)

    assert res.semantic_status == SemanticStatus.REVIEW


def test_8_unknown_agent_safe_failure(drift_service):
    """Test 8: Unknown agent fails safely with validation error."""
    action = Action(action_type="CREATE_PAYMENT")
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-004",
        agent_id="UNKNOWN_AGENT_999",
        action=action,
    )
    with pytest.raises(WardenValidationError) as exc_info:
        drift_service.analyze_drift(req)
    assert "not registered" in str(exc_info.value)


def test_9_no_active_intent_dna(drift_service, agent_registry, intent_registry):
    """Test 9: Agent without active Intent DNA fails safely."""
    from app.models.identity import Agent

    agent_registry.register_agent(
        Agent(
            agent_id="AGENT-NO-INTENT",
            agent_name="Orphan Agent",
            role="TREASURY",
            permissions=["CREATE_PAYMENT"],
        )
    )
    action = Action(action_type="CREATE_PAYMENT")
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-005",
        agent_id="AGENT-NO-INTENT",
        action=action,
    )
    with pytest.raises(WardenValidationError) as exc_info:
        drift_service.analyze_drift(req)
    assert "No active Intent DNA found" in str(exc_info.value)


def test_10_intent_version_change(drift_service, intent_registry, agent_registry):
    """Test 10: Updating Intent DNA changes evaluation to new version."""
    intent_service = IntentDNAService(
        intent_registry=intent_registry, agent_registry=agent_registry
    )
    # Update procurement intent to a completely different domain
    intent_service.update_intent(
        "INTENT-PROCUREMENT-001",
        UpdateIntentRequest(
            objective="Manage human resources and employee payroll password credentials.",
            allowed_action_types=["UPDATE_PASSWORD", "VIEW_PAYROLL"],
        ),
    )

    action_pwd = Action(
        action_type="UPDATE_PASSWORD",
        parameters={"target": "employee_portal"},
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-TEST-006",
        agent_id="PROCUREMENT-001",
        action=action_pwd,
    )
    res, _ = drift_service.analyze_drift(req)

    assert res.intent_version == 2
    assert res.semantic_status == SemanticStatus.MATCH


def test_11_embedding_cache_hit(drift_service, embedding_cache):
    """Test 11: Repeated evaluation reuses cached intent embedding."""
    action = Action(
        action_type="CREATE_PAYMENT",
        parameters={"amount": 5000, "counterparty": "ABC_SUPPLIERS"},
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-CACHE-1",
        agent_id="PROCUREMENT-001",
        action=action,
    )
    # First call caches intent embedding
    drift_service.analyze_drift(req)
    assert (
        embedding_cache.get("PROCUREMENT-001", "INTENT-PROCUREMENT-001", 1)
        is not None
    )

    # Second call uses cache
    res2, _ = drift_service.analyze_drift(req)
    assert res2.semantic_status == SemanticStatus.MATCH


def test_12_cache_invalidation_on_update(
    drift_service, intent_registry, agent_registry, embedding_cache
):
    """Test 12: Updating Intent DNA does not reuse stale version 1 cache."""
    embedding_cache.set(
        "PROCUREMENT-001", "INTENT-PROCUREMENT-001", 1, [0.1] * 384
    )

    intent_service = IntentDNAService(
        intent_registry=intent_registry, agent_registry=agent_registry
    )
    intent_service.update_intent(
        "INTENT-PROCUREMENT-001",
        UpdateIntentRequest(objective="New objective version 2"),
    )

    action = Action(action_type="CREATE_PAYMENT")
    res, _ = drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-CACHE-2",
            agent_id="PROCUREMENT-001",
            action=action,
        )
    )

    assert res.intent_version == 2
    # Verify version 2 has its own cache entry
    assert (
        embedding_cache.get("PROCUREMENT-001", "INTENT-PROCUREMENT-001", 2)
        is not None
    )


def test_13_model_failure_produces_unavailable(drift_service, monkeypatch):
    """Test 13: Model failure produces UNAVAILABLE (never fail-open)."""

    def faulty_encode(text):
        raise RuntimeError("CUDA Out of Memory Simulation")

    monkeypatch.setattr(drift_service.embedding_service, "encode", faulty_encode)

    action = Action(action_type="CREATE_PAYMENT")
    req = AnalyzeDriftRequest(
        transaction_id="TX-FAIL-TEST",
        agent_id="PROCUREMENT-001",
        action=action,
    )
    res, event = drift_service.analyze_drift(req)

    assert res.semantic_status == SemanticStatus.UNAVAILABLE
    assert res.similarity is None
    assert "CUDA Out of Memory" in res.evidence.notes


def test_14_layer_3_lineage_generation(drift_service, provenance_service):
    """Test 14: Semantic drift analysis registers Layer 3 causal lineage DAG nodes."""
    action = Action(
        action_type="CREATE_PAYMENT",
        parameters={"amount": 5000, "counterparty": "ABC_SUPPLIERS"},
    )
    req = AnalyzeDriftRequest(
        transaction_id="TX-LIN-500",
        agent_id="PROCUREMENT-001",
        action=action,
    )
    res, _ = drift_service.analyze_drift(req)

    assert len(res.lineage_node_ids) == 5

    tx_lineage = provenance_service.get_transaction_lineage("TX-LIN-500")
    assert tx_lineage.total_nodes == 5


def test_15_transaction_isolation(drift_service, provenance_service):
    """Test 15: Nodes for TX-A do not appear in TX-B."""
    action = Action(action_type="CREATE_PAYMENT")
    drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-A", agent_id="PROCUREMENT-001", action=action
        )
    )
    drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-B", agent_id="PROCUREMENT-001", action=action
        )
    )

    tx_a = provenance_service.get_transaction_lineage("TX-A")
    tx_b = provenance_service.get_transaction_lineage("TX-B")

    ids_a = {n.node_id for n in tx_a.nodes}
    ids_b = {n.node_id for n in tx_b.nodes}
    assert ids_a.isdisjoint(ids_b)


def test_16_semantic_drift_layer_contract(drift_service):
    """Test 16: Verify SemanticDriftLayer BaseLayer contract execution."""
    layer = SemanticDriftLayer(
        agent_registry=drift_service.agent_registry,
        intent_registry=drift_service.intent_registry,
        embedding_service=drift_service.embedding_service,
        embedding_cache=drift_service.embedding_cache,
        provenance_service=drift_service.provenance_service,
    )

    layer_input = LayerInput(
        transaction_id="TX-LAYER5-TEST",
        agent_id="PROCUREMENT-001",
        data={
            "action": {
                "action_type": "CREATE_PAYMENT",
                "parameters": {
                    "amount": 5000,
                    "counterparty": "ABC_SUPPLIERS",
                },
            }
        },
    )

    event = layer.process(layer_input)
    assert isinstance(event, WardenEvent)
    assert event.layer == WardenLayer.LAYER_5_INTENT_DRIFT
    assert event.event_type == EventType.INTENT_DRIFT
    assert event.status == EventStatus.SUCCESS
