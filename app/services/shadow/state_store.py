"""Isolated state store for Shadow Ledger pre-execution simulation."""

from abc import ABC, abstractmethod
import copy
from typing import Any, Dict, Optional

DEFAULT_BASELINE_STATE: Dict[str, Any] = {
    "accounts": {
        "PROCUREMENT_ACCOUNT": 500000.0,
        "ACCOUNT_A": 100000.0,
        "ACCOUNT_B": 50000.0,
        "TREASURY": 10000000.0,
    },
    "records": {
        "EMP_001": {
            "record_id": "EMP_001",
            "name": "Alice",
            "role": "viewer",
            "department": "procurement",
            "status": "active",
        },
        "EMP_002": {
            "record_id": "EMP_002",
            "name": "Bob",
            "role": "editor",
            "department": "finance",
            "status": "active",
        },
    },
    "permissions": {
        "USER_001": "READ",
        "USER_002": "WRITE",
        "PROCUREMENT-001": "CREATE_PAYMENT",
    },
    "invoices": {
        "INV-1001": {
            "invoice_id": "INV-1001",
            "supplier": "ABC_SUPPLIERS",
            "amount": 5000.0,
            "status": "UNPAID",
        },
    },
}


class IShadowStateStore(ABC):
    """Abstract interface for Shadow Ledger state persistence."""

    @abstractmethod
    def get_real_state(self) -> Dict[str, Any]:
        """Return a copy of the current immutable real state."""
        raise NotImplementedError

    @abstractmethod
    def create_shadow_copy(self, override_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create an isolated, deep-copied shadow state for safe simulation."""
        raise NotImplementedError


class InMemoryShadowStateStore(IShadowStateStore):
    """In-memory state store guaranteeing zero production state mutation."""

    def __init__(self, initial_state: Optional[Dict[str, Any]] = None) -> None:
        self._real_state = copy.deepcopy(initial_state or DEFAULT_BASELINE_STATE)

    def get_real_state(self) -> Dict[str, Any]:
        """Return a deep copy of the real state."""
        return copy.deepcopy(self._real_state)

    def create_shadow_copy(self, override_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a detached deep copy for sandbox simulation."""
        source = override_state if override_state is not None else self._real_state
        return copy.deepcopy(source)
