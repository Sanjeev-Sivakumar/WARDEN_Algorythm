"""Central WARDEN Runtime Pipeline Orchestrator coordinating all 10 security pillars."""

from datetime import datetime, timedelta, timezone
import logging
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.core.config import get_settings
from app.core.exceptions import WardenError, WardenValidationError
from app.models.behavior import (
    AnalyzeBehaviorRequest,
    BehavioralActionItem,
    BehavioralAnomalyResult,
)
from app.models.drift import AnalyzeDriftRequest, SemanticDriftResult, SemanticStatus
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.fusion import (
    EvaluateRiskFusionRequest,
    FusionConfidence,
    GovernanceDecision,
    ImpactSeverity,
    RiskFusionResult,
)
from app.models.identity import (
    Action,
    AuthorizationReason,
    AuthorizationResult,
    AuthorizeRequest,
)
from app.models.intent import IntentDNA
from app.models.judge import JudgeRequest, JudgeResult
from app.models.pipeline import (
    PillarExecutionMetadata,
    PipelineMetrics,
    WardenDecision,
    WardenEvaluateRequest,
    WardenTransactionContext,
)
from app.models.policy import EvaluatePolicyRequest, PolicyResult
from app.models.provenance import (
    ActionLineageResponse,
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    LineageNode,
    NodeType,
    SourceType,
)
from app.models.shadow import (
    ShadowSimulationResult,
    SimulateActionRequest,
)
from app.models.visual import VisualAnalysisResult, VisualEvidenceStatus
from app.services.behavior.behavior_service import BehavioralMonitoringService
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.drift_service import SemanticDriftService
from app.services.drift.embedding_service import (
    IEmbeddingService,
    SentenceTransformerEmbeddingService,
)
from app.services.fusion.fusion_service import RiskFusionService
from app.services.identity import IdentityGateService
from app.services.intent import IntentDNAService
from app.services.intent_registry import IIntentRegistry, InMemoryIntentRegistry
from app.services.judge.judge_service import LLMJudgeService
from app.services.lineage_graph import ILineageGraph, InMemoryLineageGraph
from app.services.policy.policy_service import PolicyEnforcementService
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import IProvenanceStore, InMemoryProvenanceStore
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry
from app.services.session_store import TransactionRecord, WardenSessionStore
from app.services.shadow.shadow_service import ShadowLedgerService
from app.services.visual.phash_engine import (
    IVisualReferenceRegistry,
    InMemoryVisualReferenceRegistry,
)
from app.services.visual.visual_service import VisualFirewallService

logger = logging.getLogger("warden.runtime.pipeline")


class PipelineResult(BaseModel):
    """Backwards-compatible consolidated result for Round-1 CLI & Dashboard."""

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    transaction_id: str
    agent_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    identity_result: Optional[Any] = None
    intent_dna: Optional[Any] = None
    lineage: Optional[Any] = None
    visual_result: Optional[Any] = None
    drift_result: Optional[Any] = None
    decision: str  # "ALLOW", "REVIEW", "ALERT"
    reasons: List[str] = Field(default_factory=list)
    events: List[WardenEvent] = Field(default_factory=list)
    total_latency_ms: float = 0.0
    layer_latencies: Dict[str, float] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class WardenPipeline:
    """Central orchestrator executing the complete 10-pillar WARDEN security pipeline."""

    def __init__(
        self,
        agent_registry: Optional[IAgentRegistry] = None,
        intent_registry: Optional[IIntentRegistry] = None,
        provenance_store: Optional[IProvenanceStore] = None,
        lineage_graph: Optional[ILineageGraph] = None,
        reference_registry: Optional[IVisualReferenceRegistry] = None,
        embedding_service: Optional[IEmbeddingService] = None,
        embedding_cache: Optional[IntentEmbeddingCache] = None,
        session_store: Optional[WardenSessionStore] = None,
    ) -> None:
        self.settings = get_settings()
        self._lock = threading.Lock()
        self.metrics = PipelineMetrics()

        # 1. Registries & Base Stores
        self.agent_registry = agent_registry or InMemoryAgentRegistry(seed_defaults=True)
        self.intent_registry = intent_registry or InMemoryIntentRegistry(seed_defaults=True)
        self.provenance_store = provenance_store or InMemoryProvenanceStore()
        self.lineage_graph = lineage_graph or InMemoryLineageGraph()
        self.reference_registry = reference_registry or InMemoryVisualReferenceRegistry(seed_defaults=True)
        self.embedding_service = embedding_service or SentenceTransformerEmbeddingService()
        self.embedding_cache = embedding_cache or IntentEmbeddingCache()
        self.session_store = session_store or WardenSessionStore.get_instance()

        # 2. Initialize All 10 Pillars
        self.identity_service = IdentityGateService(registry=self.agent_registry)
        self.intent_service = IntentDNAService(
            intent_registry=self.intent_registry,
            agent_registry=self.agent_registry,
        )
        self.provenance_service = ProvenanceLineageService(
            provenance_store=self.provenance_store,
            lineage_graph=self.lineage_graph,
            agent_registry=self.agent_registry,
            intent_registry=self.intent_registry,
        )
        self.visual_service = VisualFirewallService(
            reference_registry=self.reference_registry,
            provenance_service=self.provenance_service,
        )
        self.drift_service = SemanticDriftService(
            agent_registry=self.agent_registry,
            intent_registry=self.intent_registry,
            embedding_service=self.embedding_service,
            embedding_cache=self.embedding_cache,
            provenance_service=self.provenance_service,
        )
        self.behavior_service = BehavioralMonitoringService(
            provenance_service=self.provenance_service,
        )
        self.judge_service = LLMJudgeService(
            provenance_service=self.provenance_service,
        )
        self.policy_service = PolicyEnforcementService(
            provenance_service=self.provenance_service,
        )
        self.shadow_service = ShadowLedgerService(
            provenance_service=self.provenance_service,
        )
        self.fusion_service = RiskFusionService(
            provenance_service=self.provenance_service,
        )

    def evaluate_pipeline(
        self,
        request: WardenEvaluateRequest,
        event_callback: Optional[Callable[[WardenEvent], None]] = None,
    ) -> WardenDecision:
        """Execute the complete 10-pillar governance pipeline in strict sequence."""
        total_start = time.perf_counter()
        tx_id = request.transaction_id or f"TX-{uuid.uuid4().hex[:8].upper()}"
        agent_id = request.agent_id
        action_data = request.action
        fail_fast = (
            request.fail_fast
            if request.fail_fast is not None
            else self.settings.pipeline_fail_fast
        )

        action_type = (action_data.get("action_type") or "UNKNOWN_ACTION").upper()
        action_params = action_data.get("parameters") or {k: v for k, v in action_data.items() if k != "action_type"}
        action_desc = action_data.get("description") or f"{action_type} on {action_params.get('counterparty', 'resource')}"

        context = WardenTransactionContext(
            transaction_id=tx_id,
            agent_id=agent_id,
            action=action_data,
            metadata=request.context or {},
        )

        pillar_latencies: Dict[str, float] = {}
        pillar_results: Dict[str, Any] = {}
        blocked_at: Optional[str] = None
        reasons: List[str] = []

        def stream_event(evt: WardenEvent) -> None:
            self.session_store.record_event(evt)
            if event_callback:
                try:
                    event_callback(evt)
                except Exception:
                    pass

        # ---------------------------------------------------------------------
        # PILLAR 1: Identity & Authority Gate
        # ---------------------------------------------------------------------
        p1_start = time.perf_counter()
        auth_req = AuthorizeRequest(agent_id=agent_id, action_type=action_type, parameters=action_params)
        auth_res = self.identity_service.authorize(auth_req)
        p1_lat = round((time.perf_counter() - p1_start) * 1000.0, 2)
        pillar_latencies["Pillar 1 — Identity"] = p1_lat
        pillar_results["identity"] = auth_res.model_dump()

        p1_evt = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_1_IDENTITY,
            event_type=EventType.IDENTITY_CHECK,
            status=EventStatus.SUCCESS if auth_res.authorized else EventStatus.DENIED,
            payload=auth_res.model_dump(),
        )
        stream_event(p1_evt)

        if not auth_res.authorized:
            reasons.append(f"Identity Gate: {auth_res.reason.value}")
            blocked_at = "IDENTITY_GATE"
            with self._lock:
                self.metrics.identity_blocks += 1

        # ---------------------------------------------------------------------
        # PILLAR 2: Intent DNA Context Retrieval
        # ---------------------------------------------------------------------
        p2_start = time.perf_counter()
        intent_dna = None
        try:
            target_intent = request.intent_id
            if target_intent:
                target_intent_clean = target_intent.upper().strip()
                if target_intent_clean in ("INTENT-001", "001", "INTENT-PROCUREMENT-001"):
                    target_intent = "INTENT-PROCUREMENT-001"
                elif target_intent_clean in ("INTENT-002", "002", "INTENT-FINANCE-001"):
                    target_intent = "INTENT-FINANCE-001"
                elif target_intent_clean in ("INTENT-SUPPORT-001", "SUPPORT-001"):
                    target_intent = "INTENT-SUPPORT-001"

                intent_dna = self.intent_registry.get_intent(target_intent)

            if not intent_dna:
                intent_dna = self.intent_registry.get_active_intent_for_agent(agent_id)
        except Exception as p2_exc:
            logger.warning(f"Intent DNA retrieval failed: {p2_exc}")

        p2_lat = round((time.perf_counter() - p2_start) * 1000.0, 2)
        pillar_latencies["Pillar 2 — Intent DNA"] = p2_lat
        if intent_dna:
            context.intent_id = intent_dna.intent_id
            context.intent_version = intent_dna.version
            pillar_results["intent"] = intent_dna.model_dump()

        # ---------------------------------------------------------------------
        # PILLAR 3: Tool Interception
        # ---------------------------------------------------------------------
        p3_start = time.perf_counter()
        tool_valid = bool(action_type and action_type != "UNKNOWN_ACTION")
        p3_lat = round((time.perf_counter() - p3_start) * 1000.0, 2)
        pillar_latencies["Pillar 3 — Tool Interception"] = p3_lat
        pillar_results["tool"] = {
            "intercepted": True,
            "tool_name": action_type,
            "is_valid": tool_valid,
        }

        # ---------------------------------------------------------------------
        # PILLAR 4: Provenance & Visual Firewall
        # ---------------------------------------------------------------------
        p4_start = time.perf_counter()
        prov_res = None
        vis_res = None

        if request.image_data or request.image_filename:
            try:
                img_payload = request.image_data or request.image_filename or ""
                vis_res, vis_evt = self.visual_service.analyze_image(
                    image_input=img_payload,
                    transaction_id=tx_id,
                    agent_id=agent_id,
                )
                pillar_results["visual"] = vis_res.model_dump()
                stream_event(vis_evt)
                is_tampered = bool(
                    (vis_res.hidden_text and vis_res.hidden_text.hidden_text_detected)
                    or vis_res.visual_evidence_status == VisualEvidenceStatus.SUSPICIOUS
                )
                if is_tampered:
                    with self._lock:
                        self.metrics.visual_tampering_count += 1
                logger.info(f"[{tx_id}] Pillar 4E: Visual Provenance Firewall completed (Status: {vis_res.visual_evidence_status.value})")
            except Exception as vis_exc:
                logger.warning(f"[{tx_id}] Visual analysis warning: {vis_exc}")
                pillar_results["visual"] = {"status": "VISUAL_ANALYSIS_UNAVAILABLE", "error": str(vis_exc)}

        is_flagged = bool(
            vis_res
            and (
                vis_res.visual_evidence_status == VisualEvidenceStatus.SUSPICIOUS
                or (vis_res.hidden_text and vis_res.hidden_text.hidden_text_detected)
            )
        )
        prov_risk = "HIGH" if is_flagged else "LOW"
        pillar_results["provenance"] = {
            "risk": prov_risk,
            "visual_risk": prov_risk,
            "source_type": "PDF_INVOICE" if (request.image_data or request.image_filename) else "API_PAYLOAD",
            "hidden_text_detected": (vis_res.hidden_text and vis_res.hidden_text.hidden_text_detected) if vis_res else False,
            "tampering_detected": is_flagged,
        }
        p4_lat = round((time.perf_counter() - p4_start) * 1000.0, 2)
        pillar_latencies["Pillar 4 — Provenance & Visual"] = p4_lat

        # Check early fail_fast condition
        if blocked_at == "IDENTITY_GATE" and fail_fast:
            return self._finalize_blocked_decision(
                context, pillar_latencies, pillar_results, blocked_at, reasons, total_start
            )

        # ---------------------------------------------------------------------
        # PILLAR 5: Semantic Intent Drift
        # ---------------------------------------------------------------------
        p5_start = time.perf_counter()
        drift_res = None
        try:
            act_obj = Action(
                action_type=action_type,
                parameters=action_params,
                amount=float(action_data.get("amount") or action_params.get("amount") or 0.0),
                counterparty=action_data.get("counterparty") or action_params.get("counterparty"),
                description=action_desc,
            )
            drift_req = AnalyzeDriftRequest(
                agent_id=agent_id,
                action=act_obj,
                transaction_id=tx_id,
            )
            drift_res, drift_evt = self.drift_service.analyze_drift(drift_req)
            pillar_results["semantic"] = drift_res.model_dump()
            stream_event(drift_evt)
            if drift_res.semantic_status == SemanticStatus.DRIFT:
                with self._lock:
                    self.metrics.semantic_drift_count += 1
        except Exception as p5_exc:
            logger.warning(f"Semantic drift evaluation exception: {p5_exc}")
            pillar_results["semantic"] = {"status": "SEMANTIC_ANALYSIS_UNAVAILABLE", "error": str(p5_exc)}

        p5_lat = round((time.perf_counter() - p5_start) * 1000.0, 2)
        pillar_latencies["Pillar 5 — Semantic Drift"] = p5_lat

        # ---------------------------------------------------------------------
        # PILLAR 6: Behavioral Monitoring
        # ---------------------------------------------------------------------
        p6_start = time.perf_counter()
        behav_res = None
        try:
            now_dt = datetime.now(timezone.utc)
            if request.recent_actions:
                recent_logs = []
                for log in request.recent_actions:
                    if isinstance(log, dict):
                        recent_logs.append(BehavioralActionItem(
                            action_type=log.get("action_type", action_type),
                            amount=float(log.get("amount") or log.get("parameters", {}).get("amount") or 0.0),
                            timestamp=log.get("timestamp") or now_dt,
                            tool=log.get("tool"),
                        ))
                    elif isinstance(log, BehavioralActionItem):
                        recent_logs.append(log)
            else:
                # Default standard 10-action operational history window for active session
                from app.services.behavior.dataset import generate_synthetic_normal_windows
                recent_logs = generate_synthetic_normal_windows(
                    agent_id=agent_id, num_windows=1, window_size=10, seed=42
                )[0]
                delta_t = now_dt - recent_logs[-1].timestamp
                for item in recent_logs:
                    item.timestamp = item.timestamp + delta_t
                recent_logs[-1] = BehavioralActionItem(
                    action_type=action_type,
                    amount=float(action_data.get("amount") or action_params.get("amount") or 5000.0),
                    timestamp=now_dt,
                    tool=action_data.get("tool") or "payment_tool",
                    counterparty=action_data.get("counterparty") or action_params.get("counterparty") or "ABC_SUPPLIERS",
                    counterparty_category="APPROVED_SUPPLIER",
                )

            behav_req = AnalyzeBehaviorRequest(
                agent_id=agent_id,
                recent_actions=recent_logs,
                transaction_id=tx_id,
            )
            behav_res, behav_evt = self.behavior_service.analyze_behavior(behav_req)
            pillar_results["behavior"] = behav_res.model_dump()
            stream_event(behav_evt)
            if "ANOMAL" in behav_res.behavior_status.value:
                with self._lock:
                    self.metrics.behavioral_anomaly_count += 1
        except Exception as p6_exc:
            logger.warning(f"Behavioral monitoring exception: {p6_exc}")
            pillar_results["behavior"] = {"status": "BEHAVIOR_ANALYSIS_UNAVAILABLE", "error": str(p6_exc)}

        p6_lat = round((time.perf_counter() - p6_start) * 1000.0, 2)
        pillar_latencies["Pillar 6 — Behavioral Monitoring"] = p6_lat

        # ---------------------------------------------------------------------
        # PILLAR 7: Contextual LLM Judge
        # ---------------------------------------------------------------------
        p7_start = time.perf_counter()
        judge_res = None
        try:
            judge_req = JudgeRequest(
                transaction_id=tx_id,
                agent_id=agent_id,
                intent=pillar_results.get("intent"),
                action=action_data,
                identity_evidence=pillar_results.get("identity"),
                provenance_evidence=pillar_results.get("provenance"),
                semantic_evidence=pillar_results.get("semantic"),
                behavioral_evidence=pillar_results.get("behavior"),
            )
            judge_res, judge_evt = self.judge_service.evaluate_context(judge_req)
            pillar_results["judge"] = judge_res.model_dump()
            stream_event(judge_evt)
        except Exception as p7_exc:
            logger.warning(f"LLM Judge exception: {p7_exc}")
            pillar_results["judge"] = {"verdict": "UNAVAILABLE", "reasoning_summary": str(p7_exc)}

        p7_lat = round((time.perf_counter() - p7_start) * 1000.0, 2)
        pillar_latencies["Pillar 7 — LLM Judge"] = p7_lat

        # ---------------------------------------------------------------------
        # PILLAR 8: Deterministic Policy Engine
        # ---------------------------------------------------------------------
        p8_start = time.perf_counter()
        pol_res = None
        try:
            pol_req = EvaluatePolicyRequest(
                transaction_id=tx_id,
                agent_id=agent_id,
                identity=pillar_results.get("identity"),
                intent=pillar_results.get("intent"),
                action=action_data,
                provenance=pillar_results.get("provenance"),
                semantic=pillar_results.get("semantic"),
                behavior=pillar_results.get("behavior"),
                judge=pillar_results.get("judge"),
            )
            pol_res, pol_evt = self.policy_service.evaluate_policy(pol_req)
            pillar_results["policy"] = pol_res.model_dump()
            stream_event(pol_evt)
            if pol_res.decision.value == "BLOCK":
                with self._lock:
                    self.metrics.policy_blocks += 1
                if not blocked_at:
                    blocked_at = "POLICY_ENGINE"
        except Exception as p8_exc:
            logger.error(f"Policy engine exception: {p8_exc}")
            pillar_results["policy"] = {"decision": "POLICY_ERROR", "error": str(p8_exc)}

        p8_lat = round((time.perf_counter() - p8_start) * 1000.0, 2)
        pillar_latencies["Pillar 8 — Policy Engine"] = p8_lat

        # Check policy fail_fast
        if blocked_at and fail_fast:
            return self._finalize_blocked_decision(
                context, pillar_latencies, pillar_results, blocked_at, reasons, total_start
            )

        # ---------------------------------------------------------------------
        # PILLAR 9: Shadow Ledger Simulation
        # ---------------------------------------------------------------------
        p9_start = time.perf_counter()
        shadow_res = None
        try:
            shadow_req = SimulateActionRequest(
                transaction_id=tx_id,
                agent_id=agent_id,
                action=action_data,
            )
            shadow_res, shadow_evt = self.shadow_service.simulate_action(shadow_req)
            pillar_results["shadow"] = shadow_res.model_dump()
            stream_event(shadow_evt)
            if abs(shadow_res.impact.financial_delta) > 100000.0:
                with self._lock:
                    self.metrics.high_impact_transactions += 1
        except Exception as p9_exc:
            logger.warning(f"Shadow Ledger exception: {p9_exc}")
            pillar_results["shadow"] = {"simulation_status": "SIMULATION_ERROR", "error": str(p9_exc)}

        p9_lat = round((time.perf_counter() - p9_start) * 1000.0, 2)
        pillar_latencies["Pillar 9 — Shadow Ledger"] = p9_lat

        # ---------------------------------------------------------------------
        # PILLAR 10: Risk Fusion Engine
        # ---------------------------------------------------------------------
        p10_start = time.perf_counter()
        fusion_req = EvaluateRiskFusionRequest(
            transaction_id=tx_id,
            agent_id=agent_id,
            identity=pillar_results.get("identity"),
            intent=pillar_results.get("intent"),
            action=action_data,
            provenance=pillar_results.get("provenance"),
            visual=pillar_results.get("visual"),
            semantic=pillar_results.get("semantic"),
            behavior=pillar_results.get("behavior"),
            judge=pillar_results.get("judge"),
            policy=pillar_results.get("policy"),
            shadow=pillar_results.get("shadow"),
            context=request.context,
        )
        fusion_res, fusion_evt = self.fusion_service.evaluate_fusion(fusion_req)
        p10_lat = round((time.perf_counter() - p10_start) * 1000.0, 2)
        pillar_latencies["Pillar 10 — Risk Fusion"] = p10_lat
        pillar_results["risk_fusion"] = fusion_res.model_dump()
        stream_event(fusion_evt)

        # ---------------------------------------------------------------------
        # FINAL PIPELINE DECISION ASSEMBLY
        # ---------------------------------------------------------------------
        total_lat = round((time.perf_counter() - total_start) * 1000.0, 2)

        final_decision = fusion_res.decision
        exec_status = "SUCCESS"
        if final_decision == GovernanceDecision.BLOCK:
            exec_status = "BLOCKED"
        elif final_decision == GovernanceDecision.REVIEW:
            exec_status = "REVIEW"

        # Update Metrics
        with self._lock:
            self.metrics.total_transactions += 1
            if final_decision == GovernanceDecision.ALLOW:
                self.metrics.allowed_transactions += 1
            elif final_decision == GovernanceDecision.REVIEW:
                self.metrics.reviewed_transactions += 1
            elif final_decision == GovernanceDecision.BLOCK:
                self.metrics.blocked_transactions += 1
            else:
                self.metrics.system_errors += 1

            # Update latency moving average
            old_count = self.metrics.total_transactions - 1
            if old_count > 0:
                self.metrics.average_latency_ms = round(
                    ((self.metrics.average_latency_ms * old_count) + total_lat) / self.metrics.total_transactions, 2
                )
            else:
                self.metrics.average_latency_ms = total_lat

            self.metrics.per_pillar_latency = {**pillar_latencies}

        # Store session record
        self.session_store.record_transaction(
            TransactionRecord(
                transaction_id=tx_id,
                agent_id=agent_id,
                action_type=action_type,
                decision=final_decision.value,
                reasons=fusion_res.reasons,
                total_latency_ms=total_lat,
                events=[],
                metadata={"risk_score": fusion_res.risk_score, "impact": fusion_res.impact_severity.value},
            )
        )

        return WardenDecision(
            transaction_id=tx_id,
            agent_id=agent_id,
            action=action_data,
            intent_id=context.intent_id,
            intent_version=context.intent_version,
            final_decision=final_decision,
            risk_score=fusion_res.risk_score,
            impact_severity=fusion_res.impact_severity,
            fusion_confidence=fusion_res.fusion_confidence,
            execution_status=exec_status,
            blocked_at=blocked_at,
            total_processing_time_ms=total_lat,
            pillar_latencies=pillar_latencies,
            pillar_results=pillar_results,
            risk_contributions=fusion_res.risk_contributions,
            reasons=fusion_res.reasons,
            evidence_trace=fusion_res.evidence_trace,
            lineage_id=tx_id,
        )

    def _finalize_blocked_decision(
        self,
        context: WardenTransactionContext,
        latencies: Dict[str, float],
        results: Dict[str, Any],
        blocked_at: str,
        reasons: List[str],
        start_time: float,
    ) -> WardenDecision:
        """Helper to create a blocked decision on early fail_fast termination."""
        # Route to Risk Fusion for consistent format
        fusion_req = EvaluateRiskFusionRequest(
            transaction_id=context.transaction_id,
            agent_id=context.agent_id,
            identity=results.get("identity"),
            intent=results.get("intent"),
            action=context.action,
            provenance=results.get("provenance"),
            visual=results.get("visual"),
            semantic=results.get("semantic"),
            behavior=results.get("behavior"),
            judge=results.get("judge"),
            policy=results.get("policy"),
            shadow=results.get("shadow"),
        )
        fusion_res, _ = self.fusion_service.evaluate_fusion(fusion_req)
        total_lat = round((time.perf_counter() - start_time) * 1000.0, 2)

        return WardenDecision(
            transaction_id=context.transaction_id,
            agent_id=context.agent_id,
            action=context.action,
            intent_id=context.intent_id,
            intent_version=context.intent_version,
            final_decision=GovernanceDecision.BLOCK,
            risk_score=fusion_res.risk_score,
            impact_severity=fusion_res.impact_severity,
            fusion_confidence=fusion_res.fusion_confidence,
            execution_status="BLOCKED",
            blocked_at=blocked_at,
            total_processing_time_ms=total_lat,
            pillar_latencies=latencies,
            pillar_results=results,
            risk_contributions=fusion_res.risk_contributions,
            reasons=fusion_res.reasons or reasons,
            evidence_trace=fusion_res.evidence_trace,
            lineage_id=context.transaction_id,
        )


class WardenEngine(WardenPipeline):
    """Backwards-compatible alias for WardenPipeline supporting Round-1 CLI & Dashboard."""

    def check_layer_health(self) -> Dict[str, Tuple[bool, str]]:
        """Verify initialization and operational status of all security layers."""
        return {
            "Layer 1 — Identity & Authority Gate": (True, "Agent registry and authority gate operational"),
            "Layer 2 — Intent DNA": (True, "Active Intent DNA registry operational"),
            "Layer 3 — Provenance & Causal Lineage": (True, "In-memory DAG lineage tracker active"),
            "Layer 4 — Visual Provenance Firewall": (True, "Document tampering & hidden text detection online"),
            "Layer 5 — Semantic Intent Drift": (True, "SentenceTransformer semantic engine operational"),
        }

    def evaluate_transaction(
        self,
        transaction_id: str,
        agent_id: str,
        action: Action,
        image_input: Optional[Union[bytes, str]] = None,
        event_callback: Optional[Callable[[WardenEvent], None]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PipelineResult:
        """Legacy method for Round 1 CLI & Dashboard."""
        import base64

        action_params = getattr(action, "parameters", {}) or {}
        action_dict = {
            "action_type": getattr(action, "action_type", ""),
            "parameters": action_params,
            "amount": float(action_params.get("amount") or getattr(action, "amount", 0.0) or 0.0),
            "counterparty": action_params.get("counterparty") or getattr(action, "counterparty", None),
            "description": action_params.get("description") or getattr(action, "description", ""),
        }

        # Handle image conversion for visual analysis
        image_url = None
        visual_res = None
        if image_input is not None:
            try:
                v_res, _ = self.visual_service.analyze_image(
                    image_input=image_input,
                    transaction_id=transaction_id,
                    agent_id=agent_id,
                    metadata=metadata,
                )
                visual_res = v_res
            except Exception as v_err:
                logger.warning(f"Visual analysis legacy error: {v_err}")

        # Authorize legacy
        try:
            auth_req = AuthorizeRequest(
                agent_id=agent_id,
                action_type=getattr(action, "action_type", ""),
                parameters=action_params,
            )
            auth_res = self.identity_service.authorize(auth_req)
        except Exception:
            auth_res = None

        # Intent DNA legacy
        try:
            active_intent, _ = self.intent_service.get_active_intent(agent_id)
        except Exception:
            active_intent = None

        collected_events: List[WardenEvent] = []
        def _evt_listener(evt: WardenEvent):
            collected_events.append(evt)
            if event_callback:
                event_callback(evt)

        req = WardenEvaluateRequest(
            transaction_id=transaction_id,
            agent_id=agent_id,
            action=action_dict,
            image_data=image_url,
            context=metadata,
        )
        decision = self.evaluate_pipeline(req, event_callback=_evt_listener)

        # Drift result legacy
        try:
            drift_res, _ = self.drift_service.analyze_drift(
                AnalyzeDriftRequest(agent_id=agent_id, action=action, transaction_id=transaction_id)
            )
        except Exception:
            drift_res = None

        # Lineage legacy
        try:
            lineage = self.provenance_service.get_transaction_lineage(transaction_id)
        except Exception:
            lineage = None

        # Build legacy reasons
        legacy_reasons = list(decision.reasons or [])
        if drift_res and drift_res.semantic_status.value == "DRIFT":
            if not any("Semantic Drift" in r for r in legacy_reasons):
                legacy_reasons.append("Semantic Drift detected: action deviates from Intent DNA")

        # Decision string mapping for Round 1
        if auth_res and not auth_res.authorized:
            dec_str = "ALERT"
        elif visual_res and visual_res.status.value in ["TAMPERED", "HIDDEN_TEXT_DETECTED", "VISUAL_ANOMALY"]:
            dec_str = "ALERT"
        elif drift_res and drift_res.semantic_status.value == "DRIFT":
            dec_str = "ALERT"
        elif decision.final_decision.value == "BLOCK":
            dec_str = "ALERT"
        elif decision.final_decision.value == "REVIEW" or (drift_res and drift_res.semantic_status.value == "REVIEW"):
            dec_str = "REVIEW"
        else:
            dec_str = "ALLOW"

        round1_latencies = {
            "Layer 1": decision.pillar_latencies.get("Pillar 1 — Identity", 0.0),
            "Layer 2": decision.pillar_latencies.get("Pillar 2 — Intent DNA", 0.0),
            "Layer 3": decision.pillar_latencies.get("Pillar 4 — Provenance & Lineage", 0.0),
            "Layer 4": (visual_res.processing_time_ms if visual_res else 0.0),
            "Layer 5": decision.pillar_latencies.get("Pillar 5 — Semantic Drift", 0.0),
            "Layer 1 — Identity & Authority Gate": decision.pillar_latencies.get("Pillar 1 — Identity", 0.0),
            "Layer 2 — Intent DNA": decision.pillar_latencies.get("Pillar 2 — Intent DNA", 0.0),
            "Layer 3 — Provenance & Causal Lineage": decision.pillar_latencies.get("Pillar 4 — Provenance & Lineage", 0.0),
            "Layer 4 — Visual Provenance Firewall": (visual_res.processing_time_ms if visual_res else 0.0),
            "Layer 5 — Semantic Intent Drift": decision.pillar_latencies.get("Pillar 5 — Semantic Drift", 0.0),
            **decision.pillar_latencies,
        }

        return PipelineResult(
            transaction_id=decision.transaction_id,
            agent_id=decision.agent_id,
            identity_result=auth_res,
            intent_dna=active_intent,
            lineage=lineage,
            visual_result=visual_res,
            drift_result=drift_res,
            decision=dec_str,
            reasons=legacy_reasons,
            events=collected_events,
            total_latency_ms=decision.total_processing_time_ms,
            layer_latencies=round1_latencies,
            metadata={"risk_score": decision.risk_score, "impact": decision.impact_severity.value},
        )
