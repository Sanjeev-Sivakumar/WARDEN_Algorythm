"""Shadow Ledger simulation service orchestrating state isolation, diffing, and lineage."""

from datetime import datetime, timezone
import logging
import time
from typing import Optional, Tuple
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import LineageNode, NodeType
from app.models.shadow import (
    ImpactSummary,
    ShadowSimulationResult,
    SimulateActionRequest,
    SimulationStatus,
)
from app.services.provenance_service import ProvenanceLineageService
from app.services.shadow.diff import compute_state_diff, hash_state
from app.services.shadow.simulators import ShadowSimulatorRouter
from app.services.shadow.state_store import (
    IShadowStateStore,
    InMemoryShadowStateStore,
)

logger = logging.getLogger("warden.shadow.service")


class ShadowLedgerService:
    """Enterprise transaction simulation engine executing safe pre-execution state modeling."""

    def __init__(
        self,
        state_store: Optional[IShadowStateStore] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
    ) -> None:
        self.state_store = state_store or InMemoryShadowStateStore()
        self.provenance_service = provenance_service
        self.router = ShadowSimulatorRouter()

    def get_state_snapshot(self) -> dict:
        """Retrieve copy of baseline state."""
        return self.state_store.get_real_state()

    def simulate_action(
        self, request: SimulateActionRequest
    ) -> Tuple[ShadowSimulationResult, WardenEvent]:
        """Perform zero-side-effect sandbox simulation of proposed action."""
        start_time = time.perf_counter()
        tx_id = request.transaction_id
        agent_id = request.agent_id
        action = request.action
        action_type = (action.get("action_type") or "UNKNOWN").upper()

        # 1. Create Isolated Deep-Copied Shadow State
        before_state = self.state_store.create_shadow_copy(request.initial_state)
        before_hash = hash_state(before_state)

        # 2. Identify Domain Simulator
        sim, status = self.router.get_simulator(action_type)
        if sim is None:
            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            result = ShadowSimulationResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                action_type=action_type,
                simulation_status=SimulationStatus.UNSUPPORTED_ACTION,
                before_state=before_state,
                after_state=before_state,
                diff={},
                side_effects=[],
                impact=ImpactSummary(),
                before_state_hash=before_hash,
                after_state_hash=before_hash,
                anomalies=[f"Action type '{action_type}' is not supported for simulation."],
                processing_time_ms=latency_ms,
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_9_SHADOW_LEDGER,
                event_type=EventType.CUSTOM,
                status=EventStatus.FLAGGED,
                payload=result.model_dump(),
                metadata={"simulation_status": "UNSUPPORTED_ACTION"},
            )
            return result, event

        try:
            # 3. Simulate on Isolated Shadow Copy
            after_state, side_effects, impact, anomalies = sim.simulate(
                shadow_state=before_state, action=action
            )

            # 4. Compute State Diff & After-State Hash
            diff = compute_state_diff(before_state, after_state)
            after_hash = hash_state(after_state)

            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            result = ShadowSimulationResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                action_type=action_type,
                simulation_status=SimulationStatus.SIMULATED,
                before_state=before_state,
                after_state=after_state,
                diff=diff,
                side_effects=side_effects,
                impact=impact,
                before_state_hash=before_hash,
                after_state_hash=after_hash,
                anomalies=anomalies,
                processing_time_ms=latency_ms,
            )

            # 5. Attach to Layer 3 Causal Lineage DAG
            if self.provenance_service:
                try:
                    sim_node = LineageNode(
                        transaction_id=tx_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        metadata={
                            "layer": "LAYER_9_SHADOW_LEDGER",
                            "simulation_id": result.simulation_id,
                            "action_type": action_type,
                            "financial_delta": impact.financial_delta,
                            "privilege_escalation": impact.privilege_escalation,
                            "state_changed": impact.state_changed,
                            "latency_ms": latency_ms,
                        },
                    )
                    self.provenance_service.lineage_graph.add_node(sim_node)
                except Exception as p_exc:
                    logger.warning(f"Failed attaching Shadow Ledger node to DAG: {p_exc}")

            # 6. Emit WardenEvent
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_9_SHADOW_LEDGER,
                event_type=EventType.CUSTOM,
                status=EventStatus.SUCCESS,
                payload=result.model_dump(),
                metadata={"latency_ms": latency_ms, "simulation_status": "SIMULATED"},
            )

            return result, event

        except ValueError as val_err:
            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            result = ShadowSimulationResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                action_type=action_type,
                simulation_status=SimulationStatus.INVALID_ACTION,
                before_state=before_state,
                after_state=before_state,
                diff={},
                side_effects=[],
                impact=ImpactSummary(),
                before_state_hash=before_hash,
                after_state_hash=before_hash,
                anomalies=[f"INVALID_PARAMETERS: {str(val_err)}"],
                processing_time_ms=latency_ms,
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_9_SHADOW_LEDGER,
                event_type=EventType.CUSTOM,
                status=EventStatus.ERROR,
                payload=result.model_dump(),
                metadata={"error": str(val_err)},
            )
            return result, event

        except Exception as exc:
            logger.error(f"Shadow Ledger simulation failure for {tx_id}: {exc}", exc_info=True)
            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            result = ShadowSimulationResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                action_type=action_type,
                simulation_status=SimulationStatus.SIMULATION_ERROR,
                before_state=before_state,
                after_state=before_state,
                diff={},
                side_effects=[],
                impact=ImpactSummary(),
                before_state_hash=before_hash,
                after_state_hash=before_hash,
                anomalies=[f"SIMULATION_FAILURE: {str(exc)}"],
                processing_time_ms=latency_ms,
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_9_SHADOW_LEDGER,
                event_type=EventType.CUSTOM,
                status=EventStatus.ERROR,
                payload=result.model_dump(),
                metadata={"error": str(exc)},
            )
            return result, event
