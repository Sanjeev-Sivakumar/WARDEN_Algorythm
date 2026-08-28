"""Semantic Intent Drift detection service for WARDEN Layer 5."""

from datetime import datetime, timezone
import time
from typing import List, Optional, Tuple
import uuid
from app.core.exceptions import WardenValidationError
from app.core.logging import get_logger
from app.models.drift import (
    AnalyzeDriftRequest,
    BatchAnalyzeDriftRequest,
    BatchAnalyzeDriftResponse,
    SemanticDriftResult,
    SemanticEvidence,
    SemanticStatus,
    SemanticThresholds,
)
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import (
    CreateLineageNodeRequest,
    NodeType,
)
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.embedding_service import (
    IEmbeddingService,
    SentenceTransformerEmbeddingService,
)
from app.services.drift.representations import (
    ActionRepresentationBuilder,
    IntentRepresentationBuilder,
)
from app.services.intent_registry import IIntentRegistry, InMemoryIntentRegistry
from app.services.provenance_service import ProvenanceLineageService
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry

logger = get_logger("intent_drift")


class SemanticDriftService:
    """Service evaluating semantic alignment between proposed Actions and declared Intent DNA."""

    def __init__(
        self,
        agent_registry: Optional[IAgentRegistry] = None,
        intent_registry: Optional[IIntentRegistry] = None,
        embedding_service: Optional[IEmbeddingService] = None,
        embedding_cache: Optional[IntentEmbeddingCache] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
    ) -> None:
        self.agent_registry: IAgentRegistry = (
            agent_registry or InMemoryAgentRegistry(seed_defaults=True)
        )
        self.intent_registry: IIntentRegistry = (
            intent_registry or InMemoryIntentRegistry(seed_defaults=True)
        )
        self.embedding_service: IEmbeddingService = (
            embedding_service or SentenceTransformerEmbeddingService()
        )
        self.embedding_cache: IntentEmbeddingCache = (
            embedding_cache or IntentEmbeddingCache()
        )
        self.provenance_service: Optional[ProvenanceLineageService] = (
            provenance_service
        )

    def analyze_drift(
        self, request: AnalyzeDriftRequest
    ) -> Tuple[SemanticDriftResult, WardenEvent]:
        """Perform semantic drift evaluation on a single action."""
        start_time = time.perf_counter()
        agent_id = request.agent_id.strip()
        transaction_id = request.transaction_id.strip()
        thresholds = request.thresholds or SemanticThresholds()

        # Step 1: Validate Agent existence
        agent = self.agent_registry.get_agent(agent_id)
        if not agent:
            raise WardenValidationError(
                f"Agent '{agent_id}' is not registered in WARDEN."
            )

        # Step 2: Retrieve Active / Requested Intent DNA
        if request.intent_id:
            intent = self.intent_registry.get_intent(
                request.intent_id, version=request.intent_version
            )
        else:
            intent = self.intent_registry.get_active_intent_for_agent(agent_id)

        if not intent:
            raise WardenValidationError(
                f"No active Intent DNA found for agent '{agent_id}'."
            )

        # Step 3: Build Structured Natural-Language Representations
        intent_rep = IntentRepresentationBuilder.build(intent)
        action_rep = ActionRepresentationBuilder.build(request.action)

        similarity: Optional[float] = None
        status: SemanticStatus = SemanticStatus.UNAVAILABLE
        notes: Optional[str] = None

        # Step 4: Generate Embeddings and Compute Cosine Similarity
        try:
            # Check Intent Embedding Cache
            intent_emb = self.embedding_cache.get(
                agent_id=agent_id,
                intent_id=intent.intent_id,
                intent_version=intent.version,
            )
            if intent_emb is None:
                intent_emb = self.embedding_service.encode(intent_rep)
                self.embedding_cache.set(
                    agent_id=agent_id,
                    intent_id=intent.intent_id,
                    intent_version=intent.version,
                    embedding=intent_emb,
                )

            # Action Embedding
            action_emb = self.embedding_service.encode(action_rep)

            # Cosine Similarity
            similarity = self.embedding_service.compute_cosine_similarity(
                intent_emb, action_emb
            )

            # Step 5: Triage Classification
            if similarity >= thresholds.high_threshold:
                status = SemanticStatus.MATCH
            elif similarity >= thresholds.low_threshold:
                status = SemanticStatus.REVIEW
            else:
                status = SemanticStatus.DRIFT

        except Exception as exc:
            logger.error("Semantic embedding analysis failed: %s", str(exc))
            status = SemanticStatus.UNAVAILABLE
            notes = f"Model execution failure: {str(exc)}"
            similarity = None

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        analysis_id = f"DRIFT-{uuid.uuid4().hex[:8].upper()}"

        evidence = SemanticEvidence(
            intent_representation=intent_rep,
            action_representation=action_rep,
            raw_similarity=similarity,
            thresholds_used={
                "high_threshold": thresholds.high_threshold,
                "low_threshold": thresholds.low_threshold,
            },
            notes=notes,
        )

        # Step 6: Layer 3 Causal Lineage Integration
        lineage_node_ids: List[str] = []
        if self.provenance_service:
            try:
                # Node 1: Action Request
                n_act, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.ACTION_REQUEST,
                        metadata={
                            "action_type": request.action.action_type,
                            "parameters": request.action.parameters,
                        },
                    )
                )
                lineage_node_ids.append(n_act.node_id)

                # Node 2: Intent Representation
                n_int_rep, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.OBSERVATION,
                        parent_node_ids=[n_act.node_id],
                        intent_id=intent.intent_id,
                        intent_version=intent.version,
                        metadata={"description": "Intent DNA representation formatted"},
                    )
                )
                lineage_node_ids.append(n_int_rep.node_id)

                # Node 3: Action Representation
                n_act_rep, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.OBSERVATION,
                        parent_node_ids=[n_act.node_id],
                        metadata={"description": "Action representation formatted"},
                    )
                )
                lineage_node_ids.append(n_act_rep.node_id)

                # Node 4: Embedding Similarity Analysis
                n_emb, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.TRANSFORMATION,
                        parent_node_ids=[n_int_rep.node_id, n_act_rep.node_id],
                        metadata={
                            "model": self.embedding_service.model_name,
                            "similarity": similarity,
                        },
                    )
                )
                lineage_node_ids.append(n_emb.node_id)

                # Node 5: Semantic Drift Result
                n_res, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        parent_node_ids=[n_emb.node_id],
                        metadata={
                            "description": f"Semantic drift triage status: {status.value}",
                            "status": status.value,
                            "similarity": similarity,
                        },
                    )
                )
                lineage_node_ids.append(n_res.node_id)
            except Exception as exc:
                logger.warning("Failed to link Layer 3 lineage: %s", str(exc))

        result = SemanticDriftResult(
            analysis_id=analysis_id,
            transaction_id=transaction_id,
            agent_id=agent_id,
            intent_id=intent.intent_id,
            intent_version=intent.version,
            model_name=self.embedding_service.model_name,
            similarity=similarity,
            semantic_status=status,
            processing_time_ms=round(elapsed_ms, 2),
            thresholds=thresholds,
            evidence=evidence,
            timestamp=datetime.now(timezone.utc),
            lineage_node_ids=lineage_node_ids,
            metadata=request.metadata,
        )

        event = WardenEvent.create(
            transaction_id=transaction_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_5_INTENT_DRIFT,
            event_type=EventType.INTENT_DRIFT,
            status=EventStatus.SUCCESS,
            payload={
                "analysis_id": analysis_id,
                "agent_id": agent_id,
                "intent_id": intent.intent_id,
                "intent_version": intent.version,
                "similarity": similarity,
                "semantic_status": status.value,
                "model_name": self.embedding_service.model_name,
            },
            metadata={"action": "INTENT_DRIFT_ANALYSIS", "transaction_id": transaction_id},
        )

        return result, event

    def batch_analyze_drift(
        self, request: BatchAnalyzeDriftRequest
    ) -> BatchAnalyzeDriftResponse:
        """Evaluate multiple actions in batch."""
        results: List[SemanticDriftResult] = []
        matches = 0
        reviews = 0
        drifts = 0

        for action in request.actions:
            sub_req = AnalyzeDriftRequest(
                transaction_id=request.transaction_id,
                agent_id=request.agent_id,
                action=action,
                thresholds=request.thresholds,
            )
            res, _ = self.analyze_drift(sub_req)
            results.append(res)

            if res.semantic_status == SemanticStatus.MATCH:
                matches += 1
            elif res.semantic_status == SemanticStatus.REVIEW:
                reviews += 1
            elif res.semantic_status == SemanticStatus.DRIFT:
                drifts += 1

        return BatchAnalyzeDriftResponse(
            transaction_id=request.transaction_id,
            agent_id=request.agent_id,
            results=results,
            total_actions=len(results),
            match_count=matches,
            review_count=reviews,
            drift_count=drifts,
        )
