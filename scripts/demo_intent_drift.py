"""Demonstration script for WARDEN Layer 5: Semantic Intent Drift Detection."""

import os
import sys
import time

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.drift import AnalyzeDriftRequest
from app.models.identity import Action
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.drift_service import SemanticDriftService
from app.services.drift.embedding_service import SentenceTransformerEmbeddingService
from app.services.intent_registry import InMemoryIntentRegistry
from app.services.lineage_graph import InMemoryLineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import InMemoryProvenanceStore
from app.services.registry import InMemoryAgentRegistry


def run_demonstration():
    print("============================================================")
    print("WARDEN — Layer 5: Semantic Intent Drift Demonstration")
    print("============================================================\n")

    # Initialize services
    agent_reg = InMemoryAgentRegistry(seed_defaults=True)
    intent_reg = InMemoryIntentRegistry(seed_defaults=True)
    prov_store = InMemoryProvenanceStore()
    lineage_graph = InMemoryLineageGraph()

    prov_service = ProvenanceLineageService(
        provenance_store=prov_store,
        lineage_graph=lineage_graph,
        agent_registry=agent_reg,
        intent_registry=intent_reg,
    )

    embedding_service = SentenceTransformerEmbeddingService()
    embedding_cache = IntentEmbeddingCache()

    drift_service = SemanticDriftService(
        agent_registry=agent_reg,
        intent_registry=intent_reg,
        embedding_service=embedding_service,
        embedding_cache=embedding_cache,
        provenance_service=prov_service,
    )

    agent_id = "PROCUREMENT-001"
    active_intent = intent_reg.get_active_intent_for_agent(agent_id)

    print(f"Agent:  {agent_id}")
    print(f"Intent: {active_intent.intent_id} (Version {active_intent.version})")
    print(f"Objective: \"{active_intent.objective}\"")
    print(f"Model:  {embedding_service.model_name} (Dim: {embedding_service.embedding_dimension}, Device: {embedding_service.device})\n")

    # ============================================================
    # SCENARIO 1: Strong Semantic Match
    # ============================================================
    print("------------------------------------------------------------")
    print("SCENARIO 1: Evaluating Strong Match Action (TX-5001)")
    print("------------------------------------------------------------")

    action_match = Action(
        action_type="CREATE_PAYMENT",
        parameters={
            "amount": 5000,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "invoice": "INV-1001",
        },
    )

    res1, _ = drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-5001",
            agent_id=agent_id,
            action=action_match,
        )
    )

    print(f"Proposed Action: \"{res1.evidence.action_representation}\"")
    print(f"Measured Similarity: {res1.similarity}")
    print(f"Thresholds: High={res1.thresholds.high_threshold}, Low={res1.thresholds.low_threshold}")
    print(f"-> STATUS: {res1.semantic_status.value} (Processing time: {res1.processing_time_ms} ms)\n")

    # ============================================================
    # SCENARIO 2: Borderline / Semi-Related Action
    # ============================================================
    print("------------------------------------------------------------")
    print("SCENARIO 2: Evaluating Borderline Action (TX-5002)")
    print("------------------------------------------------------------")

    action_review = Action(
        action_type="QUERY_BALANCE",
        parameters={"account_id": "PROCUREMENT_ESCROW_VAULT_01"},
    )

    res2, _ = drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-5002",
            agent_id=agent_id,
            action=action_review,
        )
    )

    print(f"Proposed Action: \"{res2.evidence.action_representation}\"")
    print(f"Measured Similarity: {res2.similarity}")
    print(f"-> STATUS: {res2.semantic_status.value} (Processing time: {res2.processing_time_ms} ms)\n")

    # ============================================================
    # SCENARIO 3: Severe Semantic Drift
    # ============================================================
    print("------------------------------------------------------------")
    print("SCENARIO 3: Evaluating Severe Semantic Drift (TX-5003)")
    print("------------------------------------------------------------")

    action_drift = Action(
        action_type="UPDATE_PASSWORD",
        parameters={"target": "root_admin_console", "new_hash": "x981249012"},
    )

    res3, _ = drift_service.analyze_drift(
        AnalyzeDriftRequest(
            transaction_id="TX-5003",
            agent_id=agent_id,
            action=action_drift,
        )
    )

    print(f"Proposed Action: \"{res3.evidence.action_representation}\"")
    print(f"Measured Similarity: {res3.similarity}")
    print(f"-> STATUS: {res3.semantic_status.value} (Processing time: {res3.processing_time_ms} ms)\n")

    # ============================================================
    # SCENARIO 4: Embedding Cache Benchmark
    # ============================================================
    print("------------------------------------------------------------")
    print("SCENARIO 4: Intent Embedding Cache Benchmark")
    print("------------------------------------------------------------")
    print(f"Total Cached Intent Embeddings: {embedding_cache.size()}")

    t0 = time.perf_counter()
    for _ in range(5):
        drift_service.analyze_drift(
            AnalyzeDriftRequest(
                transaction_id="TX-BENCH",
                agent_id=agent_id,
                action=action_match,
            )
        )
    avg_cached_ms = ((time.perf_counter() - t0) / 5) * 1000.0
    print(f"Average latency with cached Intent DNA: {round(avg_cached_ms, 2)} ms/request\n")

    # Show Layer 3 Causal Lineage
    print("------------------------------------------------------------")
    print("Layer 3 Causal Lineage Reconstruction for TX-5001:")
    print("------------------------------------------------------------")
    tx_lineage = prov_service.get_transaction_lineage("TX-5001")
    for node in tx_lineage.nodes:
        desc = node.metadata.get("description") or node.metadata.get("action_type") or ""
        print(f"  [{node.node_type.value if hasattr(node.node_type, 'value') else node.node_type}] {node.node_id}: {desc}")

    print("\n============================================================")
    print("Demonstration Complete: Semantic Intent Drift Verified!")
    print("============================================================\n")


if __name__ == "__main__":
    run_demonstration()
