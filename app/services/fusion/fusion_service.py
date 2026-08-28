"""Risk Fusion service synthesizing multi-pillar signals into final governance decisions."""

from datetime import datetime, timezone
import logging
import time
from typing import Any, Dict, List, Optional, Tuple
from app.core.config import get_settings
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.fusion import (
    EvaluateRiskFusionRequest,
    FusionConfidence,
    GovernanceDecision,
    ImpactSeverity,
    RiskContributions,
    RiskFusionResult,
)
from app.models.provenance import LineageNode, NodeType
from app.services.fusion.impact_assessor import assess_impact_severity
from app.services.fusion.normalizer import (
    normalize_behavioral_risk,
    normalize_impact_risk,
    normalize_judge_risk,
    normalize_provenance_risk,
    normalize_semantic_risk,
)
from app.services.provenance_service import ProvenanceLineageService

logger = logging.getLogger("warden.fusion.service")


class RiskFusionService:
    """Central analytical governance authority combining evidence across Pillars 1-9."""

    def __init__(
        self,
        provenance_service: Optional[ProvenanceLineageService] = None,
        fusion_policy_version: Optional[str] = None,
    ) -> None:
        self.settings = get_settings()
        self.provenance_service = provenance_service
        self.fusion_policy_version = (
            fusion_policy_version or self.settings.fusion_policy_version
        )

    def evaluate_fusion(
        self, request: EvaluateRiskFusionRequest
    ) -> Tuple[RiskFusionResult, WardenEvent]:
        """Synthesize all available pillar evidence to calculate final governance decision."""
        start_time = time.perf_counter()
        tx_id = request.transaction_id
        agent_id = request.agent_id
        action = request.action
        intent = request.intent or {}

        hard_violations: List[str] = []
        reasons: List[str] = []

        # =========================================================================
        # STAGE 1: HARD SECURITY CONSTRAINTS CHECK
        # =========================================================================
        identity = request.identity or {}
        is_authorized = identity.get("authorized")
        if is_authorized is None:
            is_authorized = identity.get("is_authorized", True)

        if not is_authorized:
            hard_violations.append("IDENTITY_NOT_AUTHORIZED")
            reasons.append("Agent identity is unauthorized or denied by security gate")

        policy = request.policy or {}
        pol_decision = str(policy.get("decision", "")).upper()
        pol_violations = policy.get("violations", [])

        if pol_decision == "BLOCK" or (isinstance(pol_violations, list) and len(pol_violations) > 0):
            if isinstance(pol_violations, list) and len(pol_violations) > 0:
                for v in pol_violations:
                    if v not in hard_violations:
                        hard_violations.append(str(v))
            else:
                hard_violations.append("POLICY_HARD_BLOCK")
            reasons.append("Deterministic policy engine issued hard security block")

        action_type = str(action.get("action_type", "")).upper()
        if action_type in ["DATABASE_EXPORT", "DELETE_DATA", "EXECUTE_SHELL_COMMAND"]:
            if "PROHIBITED_ACTION_ATTEMPTED" not in hard_violations:
                hard_violations.append("PROHIBITED_ACTION_ATTEMPTED")
                reasons.append(f"Prohibited critical action attempted: {action_type}")

        # =========================================================================
        # STAGE 2: SIGNAL NORMALIZATION & COMPOSITE RISK SCORING
        # =========================================================================
        sem_risk, sem_reason = normalize_semantic_risk(request.semantic)
        behav_risk, behav_reason = normalize_behavioral_risk(request.behavior)
        prov_risk, prov_reason = normalize_provenance_risk(request.provenance, request.visual)
        judge_risk, judge_reason = normalize_judge_risk(request.judge)
        impact_risk, impact_reason = normalize_impact_risk(request.shadow, action)

        if sem_reason:
            reasons.append(sem_reason)
        if behav_reason:
            reasons.append(behav_reason)
        if prov_reason:
            reasons.append(prov_reason)
        if judge_reason:
            reasons.append(judge_reason)
        if impact_reason:
            reasons.append(impact_reason)

        w_sem = self.settings.fusion_weight_semantic
        w_behav = self.settings.fusion_weight_behavior
        w_prov = self.settings.fusion_weight_provenance
        w_judge = self.settings.fusion_weight_judge
        w_impact = self.settings.fusion_weight_impact

        total_weight = w_sem + w_behav + w_prov + w_judge + w_impact
        weighted_score = (
            (sem_risk * w_sem)
            + (behav_risk * w_behav)
            + (prov_risk * w_prov)
            + (judge_risk * w_judge)
            + (impact_risk * w_impact)
        ) / max(0.01, total_weight)

        composite_risk = round(max(0.0, min(100.0, weighted_score)), 2)

        contributions = RiskContributions(
            semantic_risk=round(sem_risk, 2),
            behavioral_risk=round(behav_risk, 2),
            provenance_risk=round(prov_risk, 2),
            judge_risk=round(judge_risk, 2),
            impact_risk=round(impact_risk, 2),
            total_risk_score=composite_risk,
        )

        # =========================================================================
        # STAGE 3: IMPACT SEVERITY & CONFIDENCE ASSESSMENT
        # =========================================================================
        impact_severity = assess_impact_severity(request.shadow, action)

        signals_present = sum(
            [
                1 if request.identity is not None else 0,
                1 if request.semantic is not None else 0,
                1 if request.behavior is not None else 0,
                1 if request.policy is not None else 0,
                1 if request.judge is not None else 0,
            ]
        )
        if signals_present >= 4:
            confidence = FusionConfidence.HIGH
        elif signals_present >= 2:
            confidence = FusionConfidence.MEDIUM
        else:
            confidence = FusionConfidence.LOW

        # =========================================================================
        # STAGE 4: DECISION THRESHOLDS & POLICY PRECEDENCE
        # =========================================================================
        if len(hard_violations) > 0:
            final_decision = GovernanceDecision.BLOCK
            reasons.insert(0, f"HARD BLOCK: {', '.join(hard_violations)}")
        elif composite_risk >= self.settings.fusion_threshold_review:
            final_decision = GovernanceDecision.BLOCK
            reasons.append(
                f"RISK-FUSION BLOCK: Composite risk score ({composite_risk:.1f}) meets or exceeds block threshold (≥ {self.settings.fusion_threshold_review})"
            )
        elif composite_risk >= self.settings.fusion_threshold_allow or pol_decision == "REVIEW" or sem_risk >= 70.0 or behav_risk >= 70.0 or prov_risk >= 70.0 or judge_risk >= 70.0:
            final_decision = GovernanceDecision.REVIEW
            if composite_risk >= self.settings.fusion_threshold_allow:
                reasons.append(
                    f"RISK-FUSION REVIEW: Composite risk score ({composite_risk:.1f}) requires security review (Threshold: {self.settings.fusion_threshold_allow} - {self.settings.fusion_threshold_review - 0.1:.1f})"
                )
            elif pol_decision == "REVIEW":
                reasons.append("RISK-FUSION REVIEW: Deterministic policy engine flagged action for security review")
            elif sem_risk >= 70.0:
                reasons.append(f"RISK-FUSION REVIEW: Severe semantic intent drift ({sem_risk:.1f} pts) requires human review")
            elif behav_risk >= 70.0:
                reasons.append(f"RISK-FUSION REVIEW: Severe behavioral anomaly ({behav_risk:.1f} pts) requires human review")
            elif prov_risk >= 70.0:
                reasons.append(f"RISK-FUSION REVIEW: High visual/provenance tampering risk ({prov_risk:.1f} pts) requires human review")
            elif judge_risk >= 70.0:
                reasons.append(f"RISK-FUSION REVIEW: LLM Contextual Judge flagged action ({judge_risk:.1f} pts) for human review")
        else:
            final_decision = GovernanceDecision.ALLOW
            reasons.append(
                f"RISK-FUSION ALLOW: Composite risk score ({composite_risk:.1f}) within safe operating threshold (< {self.settings.fusion_threshold_allow})"
            )

        latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

        # Build consolidated evidence trace
        evidence_trace: Dict[str, Any] = {
            "identity": request.identity,
            "intent": request.intent,
            "action": request.action,
            "semantic": request.semantic,
            "behavior": request.behavior,
            "provenance": request.provenance,
            "visual": request.visual,
            "judge": request.judge,
            "policy": request.policy,
            "shadow": request.shadow,
        }

        result = RiskFusionResult(
            transaction_id=tx_id,
            agent_id=agent_id,
            intent_id=intent.get("intent_id"),
            intent_version=intent.get("version"),
            risk_score=composite_risk,
            impact_severity=impact_severity,
            fusion_confidence=confidence,
            decision=final_decision,
            hard_constraints_violated=hard_violations,
            risk_contributions=contributions,
            reasons=list(dict.fromkeys(reasons)),
            evidence_trace=evidence_trace,
            policy_decision=pol_decision if pol_decision else None,
            fusion_policy_version=self.fusion_policy_version,
            processing_time_ms=latency_ms,
        )

        # 5. Attach to Layer 3 Causal Lineage DAG
        if self.provenance_service:
            try:
                fusion_node = LineageNode(
                    transaction_id=tx_id,
                    agent_id=agent_id,
                    node_type=NodeType.SECURITY_CHECK,
                    metadata={
                        "layer": "LAYER_10_RISK_FUSION",
                        "fusion_id": result.fusion_id,
                        "decision": final_decision.value,
                        "risk_score": composite_risk,
                        "impact_severity": impact_severity.value,
                        "latency_ms": latency_ms,
                    },
                )
                self.provenance_service.lineage_graph.add_node(fusion_node)
            except Exception as p_exc:
                logger.warning(f"Failed attaching Risk Fusion node to DAG: {p_exc}")

        # 6. Emit WardenEvent
        status_map = {
            GovernanceDecision.ALLOW: EventStatus.SUCCESS,
            GovernanceDecision.REVIEW: EventStatus.FLAGGED,
            GovernanceDecision.BLOCK: EventStatus.DENIED,
            GovernanceDecision.SYSTEM_ERROR: EventStatus.ERROR,
        }
        event = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_10_RISK_FUSION,
            event_type=EventType.RISK_DECISION,
            status=status_map.get(final_decision, EventStatus.FLAGGED),
            payload=result.model_dump(),
            metadata={
                "decision": final_decision.value,
                "risk_score": composite_risk,
                "latency_ms": latency_ms,
            },
        )

        return result, event
