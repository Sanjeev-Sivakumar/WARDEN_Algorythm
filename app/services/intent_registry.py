"""Intent DNA Registry interface and in-memory implementation for WARDEN Layer 2."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from app.core.exceptions import WardenError
from app.models.intent import IntentConstraints, IntentDNA


class IntentRegistryError(WardenError):
    """Exception raised when an Intent Registry operation fails."""


class IIntentRegistry(ABC):
    """Abstract interface for storing and versioning agent Intent DNA."""

    @abstractmethod
    def create_intent(self, intent: IntentDNA) -> IntentDNA:
        """Store a new Intent DNA record."""
        raise NotImplementedError

    @abstractmethod
    def get_intent(
        self, intent_id: str, version: Optional[int] = None
    ) -> Optional[IntentDNA]:
        """Retrieve an Intent DNA by ID (active version if version is None, or specific version)."""
        raise NotImplementedError

    @abstractmethod
    def get_active_intent_for_agent(self, agent_id: str) -> Optional[IntentDNA]:
        """Retrieve the currently active Intent DNA for a given agent."""
        raise NotImplementedError

    @abstractmethod
    def update_intent(self, intent_id: str, new_version_intent: IntentDNA) -> IntentDNA:
        """Append a new immutable version of an existing Intent DNA."""
        raise NotImplementedError

    @abstractmethod
    def get_intent_versions(self, intent_id: str) -> List[IntentDNA]:
        """Retrieve all historical versions for a given Intent DNA ID."""
        raise NotImplementedError

    @abstractmethod
    def list_intents(self) -> List[IntentDNA]:
        """List all active Intent DNA records."""
        raise NotImplementedError

    @abstractmethod
    def exists(self, intent_id: str) -> bool:
        """Check whether an intent ID exists."""
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        """Clear all stored intent data."""
        raise NotImplementedError


class InMemoryIntentRegistry(IIntentRegistry):
    """Thread-safe in-memory implementation of IIntentRegistry with immutable versioning."""

    def __init__(self, seed_defaults: bool = True) -> None:
        # intent_id -> {version_number: IntentDNA}
        self._history: Dict[str, Dict[int, IntentDNA]] = {}
        # intent_id -> active_version
        self._active_versions: Dict[str, int] = {}
        # agent_id -> intent_id
        self._agent_active_intent: Dict[str, str] = {}

        if seed_defaults:
            self._seed_default_intents()

    def _seed_default_intents(self) -> None:
        """Seed default baseline Intent DNA records for standard agents."""
        default_intents = [
            IntentDNA(
                intent_id="INTENT-PROCUREMENT-001",
                agent_id="PROCUREMENT-001",
                objective="Process approved supplier invoices and generate payments",
                allowed_action_types=[
                    "READ_INVOICE",
                    "CREATE_PAYMENT",
                    "VIEW_BALANCE",
                ],
                allowed_resources=["INVOICE_SYSTEM", "PAYMENT_GATEWAY"],
                allowed_counterparties=["APPROVED_SUPPLIERS"],
                constraints=IntentConstraints(
                    max_payment_amount=100000.0,
                    currency="INR",
                    allowed_regions=["IN"],
                    allowed_hours={"start": "09:00", "end": "18:00"},
                ),
                version=1,
                is_active=True,
                metadata={"seeded": True, "department": "Procurement"},
            ),
            IntentDNA(
                intent_id="INTENT-SUPPORT-001",
                agent_id="SUPPORT-001",
                objective="Customer support inquiry handling and payment status verification",
                allowed_action_types=["READ_CUSTOMER", "VIEW_PAYMENT_STATUS"],
                allowed_resources=["CUSTOMER_CRM", "PAYMENT_STATUS_API"],
                allowed_counterparties=["REGISTERED_CUSTOMERS"],
                constraints=IntentConstraints(
                    allowed_regions=["IN", "US", "EU"],
                ),
                version=1,
                is_active=True,
                metadata={"seeded": True, "department": "Support"},
            ),
            IntentDNA(
                intent_id="INTENT-FINANCE-001",
                agent_id="FINANCE-001",
                objective="Treasury management, balance monitoring, and payment authorizations",
                allowed_action_types=[
                    "READ_BALANCE",
                    "CREATE_PAYMENT",
                    "APPROVE_PAYMENT",
                    "VIEW_PAYMENT_STATUS",
                ],
                allowed_resources=["TREASURY_CORE", "PAYMENT_SYSTEM"],
                allowed_counterparties=["APPROVED_VENDORS", "INTERNAL_TRANSFERS"],
                constraints=IntentConstraints(
                    max_payment_amount=1000000.0,
                    currency="INR",
                ),
                version=1,
                is_active=True,
                metadata={"seeded": True, "department": "Treasury"},
            ),
        ]

        for intent in default_intents:
            self.create_intent(intent)

    def create_intent(self, intent: IntentDNA) -> IntentDNA:
        """Register a new Intent DNA version 1."""
        if intent.intent_id in self._history:
            raise IntentRegistryError(
                f"Intent '{intent.intent_id}' already exists. Use update_intent to increment version."
            )

        self._history[intent.intent_id] = {intent.version: intent}
        self._active_versions[intent.intent_id] = intent.version
        self._agent_active_intent[intent.agent_id] = intent.intent_id
        return intent

    def get_intent(
        self, intent_id: str, version: Optional[int] = None
    ) -> Optional[IntentDNA]:
        """Retrieve an Intent DNA by ID and optional version."""
        if intent_id not in self._history:
            return None

        versions_map = self._history[intent_id]
        if version is None:
            active_v = self._active_versions.get(intent_id)
            return versions_map.get(active_v) if active_v is not None else None

        return versions_map.get(version)

    def get_active_intent_for_agent(self, agent_id: str) -> Optional[IntentDNA]:
        """Retrieve the currently active Intent DNA for an agent."""
        intent_id = self._agent_active_intent.get(agent_id)
        if not intent_id:
            return None
        return self.get_intent(intent_id)

    def update_intent(self, intent_id: str, new_version_intent: IntentDNA) -> IntentDNA:
        """Append an immutable new version to the intent's history."""
        if intent_id not in self._history:
            raise IntentRegistryError(
                f"Cannot update intent '{intent_id}'. Record not found."
            )

        # Mark prior versions as not active
        for v_num, prev_intent in self._history[intent_id].items():
            self._history[intent_id][v_num] = prev_intent.model_copy(
                update={"is_active": False}
            )

        # Store new version immutably
        self._history[intent_id][new_version_intent.version] = new_version_intent
        self._active_versions[intent_id] = new_version_intent.version
        self._agent_active_intent[new_version_intent.agent_id] = intent_id
        return new_version_intent

    def get_intent_versions(self, intent_id: str) -> List[IntentDNA]:
        """Return all historical versions sorted by version number."""
        if intent_id not in self._history:
            return []
        versions = list(self._history[intent_id].values())
        versions.sort(key=lambda x: x.version)
        return versions

    def list_intents(self) -> List[IntentDNA]:
        """List all active Intent DNA records across all intents."""
        active_list = []
        for intent_id, active_v in self._active_versions.items():
            intent = self._history[intent_id].get(active_v)
            if intent:
                active_list.append(intent)
        return active_list

    def exists(self, intent_id: str) -> bool:
        """Check whether an intent ID exists."""
        return intent_id in self._history

    def clear(self) -> None:
        """Clear all stored intent data."""
        self._history.clear()
        self._active_versions.clear()
        self._agent_active_intent.clear()
