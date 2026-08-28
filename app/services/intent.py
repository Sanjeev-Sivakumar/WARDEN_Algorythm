"""Intent DNA service for WARDEN Layer 2."""

from datetime import datetime, timezone
from typing import List, Optional, Tuple
import uuid
from app.core.exceptions import WardenValidationError
from app.core.logging import get_logger
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.intent import (
    CreateIntentRequest,
    IntentConstraints,
    IntentDNA,
    IntentSnapshot,
    UpdateIntentRequest,
)
from app.services.intent_registry import IIntentRegistry, InMemoryIntentRegistry
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry

logger = get_logger("intent_dna")


class IntentDNAService:
    """Service for establishing, versioning, and inspecting agent Intent DNA."""

    def __init__(
        self,
        intent_registry: Optional[IIntentRegistry] = None,
        agent_registry: Optional[IAgentRegistry] = None,
    ) -> None:
        self.intent_registry: IIntentRegistry = (
            intent_registry or InMemoryIntentRegistry()
        )
        self.agent_registry: IAgentRegistry = (
            agent_registry or InMemoryAgentRegistry()
        )

    def create_intent(
        self, request: CreateIntentRequest
    ) -> Tuple[IntentDNA, WardenEvent]:
        """Create a new baseline Intent DNA (Version 1) for a registered agent."""
        agent_id = request.agent_id.strip() if request.agent_id else ""
        objective = request.objective.strip() if request.objective else ""

        # Step 1: Validate agent_id
        if not agent_id:
            logger.warning("Intent creation rejected: agent_id is missing or empty")
            raise WardenValidationError("Agent ID must be provided and non-empty.")

        # Step 2: Validate agent existence in Agent Registry (Layer 1 integration)
        agent = self.agent_registry.get_agent(agent_id)
        if not agent:
            logger.warning(
                "Intent creation rejected: Agent '%s' is not registered", agent_id
            )
            raise WardenValidationError(
                f"Cannot create Intent DNA for unknown agent '{agent_id}'."
            )

        # Step 3: Validate objective
        if not objective:
            logger.warning(
                "Intent creation rejected for agent '%s': Objective is empty", agent_id
            )
            raise WardenValidationError("Objective must be provided and non-empty.")

        # Parse constraints
        if isinstance(request.constraints, IntentConstraints):
            constraints = request.constraints
        elif isinstance(request.constraints, dict):
            constraints = IntentConstraints(**request.constraints)
        else:
            constraints = IntentConstraints()

        intent_id = (
            request.intent_id.strip()
            if request.intent_id and request.intent_id.strip()
            else f"INTENT-{agent_id}"
        )

        now = datetime.now(timezone.utc)
        intent = IntentDNA(
            intent_id=intent_id,
            agent_id=agent_id,
            objective=objective,
            allowed_action_types=request.allowed_action_types,
            allowed_resources=request.allowed_resources,
            allowed_counterparties=request.allowed_counterparties,
            constraints=constraints,
            version=1,
            is_active=True,
            created_at=now,
            updated_at=now,
            metadata=request.metadata,
        )

        # Step 4: Persist in Intent Registry
        saved_intent = self.intent_registry.create_intent(intent)
        logger.info(
            "Created Intent DNA '%s' (v1) for agent '%s'", intent_id, agent_id
        )

        # Step 5: Generate WARDEN Security Event
        event = WardenEvent.create(
            transaction_id=f"TX-INTENT-CREATE-{uuid.uuid4().hex[:8].upper()}",
            agent_id=agent_id,
            layer=WardenLayer.LAYER_2_INTENT_DNA,
            event_type=EventType.INTENT_CREATED,
            status=EventStatus.SUCCESS,
            payload={
                "intent_id": saved_intent.intent_id,
                "version": saved_intent.version,
                "objective": saved_intent.objective,
                "allowed_action_types": saved_intent.allowed_action_types,
                "allowed_resources": saved_intent.allowed_resources,
                "allowed_counterparties": saved_intent.allowed_counterparties,
                "constraints": saved_intent.constraints.model_dump(mode="json"),
            },
            metadata={
                "action": "CREATE_INTENT",
                "version": saved_intent.version,
                "agent_id": agent_id,
            },
        )

        return saved_intent, event

    def update_intent(
        self, intent_id: str, request: UpdateIntentRequest
    ) -> Tuple[IntentDNA, WardenEvent]:
        """Update an existing Intent DNA, generating an immutable incremental version."""
        current = self.intent_registry.get_intent(intent_id)
        if not current:
            logger.warning(
                "Intent update rejected: Intent '%s' does not exist", intent_id
            )
            raise WardenValidationError(
                f"Cannot update intent. Record '{intent_id}' not found."
            )

        now = datetime.now(timezone.utc)
        new_version = current.version + 1

        # Determine updated fields
        new_objective = (
            request.objective.strip()
            if request.objective is not None and request.objective.strip()
            else current.objective
        )
        new_action_types = (
            request.allowed_action_types
            if request.allowed_action_types is not None
            else current.allowed_action_types
        )
        new_resources = (
            request.allowed_resources
            if request.allowed_resources is not None
            else current.allowed_resources
        )
        new_counterparties = (
            request.allowed_counterparties
            if request.allowed_counterparties is not None
            else current.allowed_counterparties
        )

        if request.constraints is not None:
            if isinstance(request.constraints, IntentConstraints):
                new_constraints = request.constraints
            elif isinstance(request.constraints, dict):
                new_constraints = IntentConstraints(**request.constraints)
            else:
                new_constraints = current.constraints
        else:
            new_constraints = current.constraints

        merged_metadata = dict(current.metadata)
        if request.metadata:
            merged_metadata.update(request.metadata)
        merged_metadata["previous_version"] = current.version

        new_intent = IntentDNA(
            intent_id=current.intent_id,
            agent_id=current.agent_id,
            objective=new_objective,
            allowed_action_types=new_action_types,
            allowed_resources=new_resources,
            allowed_counterparties=new_counterparties,
            constraints=new_constraints,
            version=new_version,
            is_active=True,
            created_at=current.created_at,
            updated_at=now,
            metadata=merged_metadata,
        )

        updated_intent = self.intent_registry.update_intent(intent_id, new_intent)
        logger.info(
            "Updated Intent DNA '%s' to version %d for agent '%s'",
            intent_id,
            new_version,
            current.agent_id,
        )

        # Generate WARDEN Security Event
        event = WardenEvent.create(
            transaction_id=f"TX-INTENT-UPDATE-{uuid.uuid4().hex[:8].upper()}",
            agent_id=current.agent_id,
            layer=WardenLayer.LAYER_2_INTENT_DNA,
            event_type=EventType.INTENT_UPDATED,
            status=EventStatus.SUCCESS,
            payload={
                "intent_id": updated_intent.intent_id,
                "version": updated_intent.version,
                "previous_version": current.version,
                "objective": updated_intent.objective,
                "allowed_action_types": updated_intent.allowed_action_types,
                "allowed_resources": updated_intent.allowed_resources,
                "allowed_counterparties": updated_intent.allowed_counterparties,
                "constraints": updated_intent.constraints.model_dump(mode="json"),
            },
            metadata={
                "action": "UPDATE_INTENT",
                "version": updated_intent.version,
                "previous_version": current.version,
                "agent_id": current.agent_id,
            },
        )

        return updated_intent, event

    def get_intent(
        self, intent_id: str, version: Optional[int] = None
    ) -> Optional[IntentDNA]:
        """Retrieve an Intent DNA by ID and optional version."""
        return self.intent_registry.get_intent(intent_id, version=version)

    def get_active_intent_for_agent(self, agent_id: str) -> Optional[IntentDNA]:
        """Retrieve the currently active Intent DNA for an agent."""
        return self.intent_registry.get_active_intent_for_agent(agent_id)

    def get_intent_snapshot(self, agent_id: str) -> Optional[IntentSnapshot]:
        """Produce an audit snapshot of the active Intent DNA for an agent."""
        intent = self.get_active_intent_for_agent(agent_id)
        if not intent:
            return None

        return IntentSnapshot(
            intent_id=intent.intent_id,
            agent_id=intent.agent_id,
            version=intent.version,
            objective=intent.objective,
            allowed_action_types=intent.allowed_action_types,
            allowed_resources=intent.allowed_resources,
            allowed_counterparties=intent.allowed_counterparties,
            constraints=intent.constraints,
            retrieved_at=datetime.now(timezone.utc),
            metadata=intent.metadata,
        )

    def get_intent_versions(self, intent_id: str) -> List[IntentDNA]:
        """Retrieve full version history for an intent."""
        return self.intent_registry.get_intent_versions(intent_id)

    def list_intents(self) -> List[IntentDNA]:
        """List all active Intent DNA records."""
        return self.intent_registry.list_intents()
