"""Deterministic Policy Enforcement Service."""

from datetime import datetime, timezone
import logging
import time
from typing import Optional, Tuple
from app.core.config import get_settings
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.policy import (
    EvaluatePolicyRequest,
    PolicyDecision,
    PolicyInput,
    PolicyResult,
)
from app.models.provenance import LineageNode, NodeType
from app.services.policy.engine import IPolicyEngine, RegoPolicyEngine
from app.services.provenance_service import ProvenanceLineageService

logger = logging.getLogger("warden.policy.service")


class PolicyEnforcementService:
    """Enterprise deterministic policy enforcement service executing Rego rules."""

    def __init__(
        self,
        engine: Optional[IPolicyEngine] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
        policy_version: Optional[str] = None,
    ) -> None:
        self.provenance_service = provenance_service
        settings = get_settings()
        self.policy_version = policy_version or settings.policy_version

        if engine is not None:
            self.engine = engine
        else:
            self.engine = RegoPolicyEngine(
                opa_url=settings.opa_url,
                max_payment_amount=settings.policy_max_payment_amount,
            )

    def check_health(self) -> bool:
        """Check if policy engine is operational."""
        return self.engine.check_health()

    def evaluate_policy(
        self, request: EvaluatePolicyRequest
    ) -> Tuple[PolicyResult, WardenEvent]:
        """Evaluate agent action and governance evidence against deterministic policy rules."""
        start_time = time.perf_counter()
        tx_id = request.transaction_id
        agent_id = request.agent_id

        # 1. Normalize into PolicyInput
        policy_input = PolicyInput(
            transaction_id=tx_id,
            agent_id=agent_id,
            identity=request.identity or {"authorized": True},
            intent=request.intent,
            action=request.action,
            provenance=request.provenance or {"risk": "LOW"},
            semantic=request.semantic or {"status": "MATCH", "similarity": 1.0},
            behavior=request.behavior or {"status": "NORMAL", "anomaly_score": 0.0},
            judge=request.judge or {"verdict": "ALLOW_RECOMMENDATION"},
            context=request.context,
        )

        try:
            # 2. Evaluate via Engine
            decision, matched_rules, violations, warnings = self.engine.evaluate(
                policy_input=policy_input,
                policy_version=self.policy_version,
            )

            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            evidence_summary = {
                "identity_authorized": policy_input.identity.get("authorized", True),
                "action_type": policy_input.action.get("action_type"),
                "action_amount": policy_input.action.get("amount", 0.0),
                "semantic_status": policy_input.semantic.get("status"),
                "behavior_status": policy_input.behavior.get("status"),
                "provenance_risk": policy_input.provenance.get("risk"),
                "judge_verdict": policy_input.judge.get("verdict"),
            }

            result = PolicyResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                policy_version=self.policy_version,
                decision=decision,
                matched_rules=matched_rules,
                violations=violations,
                warnings=warnings,
                evidence_summary=evidence_summary,
                processing_time_ms=latency_ms,
            )

            # 3. Attach to Layer 3 Causal Lineage DAG
            if self.provenance_service:
                try:
                    policy_node = LineageNode(
                        transaction_id=tx_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        metadata={
                            "layer": "LAYER_8_POLICY_ENGINE",
                            "policy_analysis_id": result.policy_analysis_id,
                            "policy_version": self.policy_version,
                            "decision": decision.value,
                            "violations": violations,
                            "warnings": warnings,
                            "latency_ms": latency_ms,
                        },
                    )
                    self.provenance_service.lineage_graph.add_node(policy_node)
                except Exception as p_exc:
                    logger.warning(f"Failed attaching Policy node to DAG lineage: {p_exc}")

            # 4. Emit WardenEvent
            event_status = (
                EventStatus.DENIED
                if decision == PolicyDecision.BLOCK
                else (EventStatus.FLAGGED if decision == PolicyDecision.REVIEW else EventStatus.SUCCESS)
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_8_POLICY_ENGINE,
                event_type=EventType.POLICY_EVALUATION,
                status=event_status,
                payload=result.model_dump(),
                metadata={"latency_ms": latency_ms, "decision": decision.value},
            )

            return result, event

        except ValueError as v_exc:
            logger.error(f"Policy evaluation syntax/format error for {tx_id}: {v_exc}")
            return self._create_error_result(
                tx_id=tx_id,
                agent_id=agent_id,
                decision=PolicyDecision.POLICY_ERROR,
                error_msg=str(v_exc),
                start_time=start_time,
            )
        except Exception as exc:
            logger.error(f"Policy engine unavailable for {tx_id}: {exc}", exc_info=True)
            return self._create_error_result(
                tx_id=tx_id,
                agent_id=agent_id,
                decision=PolicyDecision.POLICY_UNAVAILABLE,
                error_msg=str(exc),
                start_time=start_time,
            )

    def _create_error_result(
        self,
        tx_id: str,
        agent_id: str,
        decision: PolicyDecision,
        error_msg: str,
        start_time: float,
    ) -> Tuple[PolicyResult, WardenEvent]:
        """Generate fail-closed error or unavailable result."""
        latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        res = PolicyResult(
            transaction_id=tx_id,
            agent_id=agent_id,
            policy_version=self.policy_version,
            decision=decision,
            matched_rules=[],
            violations=[f"POLICY_FAILURE: {error_msg}"],
            warnings=[],
            evidence_summary={},
            processing_time_ms=latency_ms,
        )
        ev = WardenEvent.create(
            transaction_id=tx_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_8_POLICY_ENGINE,
            event_type=EventType.POLICY_EVALUATION,
            status=EventStatus.ERROR,
            payload=res.model_dump(),
            metadata={"error": error_msg},
        )
        return res, ev
