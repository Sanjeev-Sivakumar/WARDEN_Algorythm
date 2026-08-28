"""Provenance Store interface and in-memory implementation for WARDEN Layer 3."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from app.core.exceptions import WardenError
from app.models.provenance import ProvenanceRecord


class ProvenanceStoreError(WardenError):
    """Exception raised when a provenance store operation fails."""


class IProvenanceStore(ABC):
    """Abstract interface for storing and retrieving source provenance records."""

    @abstractmethod
    def create_provenance(self, record: ProvenanceRecord) -> ProvenanceRecord:
        """Persist a new provenance record."""
        raise NotImplementedError

    @abstractmethod
    def get_provenance(self, provenance_id: str) -> Optional[ProvenanceRecord]:
        """Retrieve a provenance record by ID."""
        raise NotImplementedError

    @abstractmethod
    def exists(self, provenance_id: str) -> bool:
        """Check whether a provenance ID exists."""
        raise NotImplementedError

    @abstractmethod
    def list_provenance(self) -> List[ProvenanceRecord]:
        """Retrieve all stored provenance records."""
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        """Clear all stored provenance records."""
        raise NotImplementedError


class InMemoryProvenanceStore(IProvenanceStore):
    """Thread-safe in-memory store for source provenance records."""

    def __init__(self) -> None:
        self._records: Dict[str, ProvenanceRecord] = {}

    def create_provenance(self, record: ProvenanceRecord) -> ProvenanceRecord:
        """Store a provenance record."""
        if record.provenance_id in self._records:
            raise ProvenanceStoreError(
                f"Provenance record '{record.provenance_id}' already exists."
            )
        self._records[record.provenance_id] = record
        return record

    def get_provenance(self, provenance_id: str) -> Optional[ProvenanceRecord]:
        """Retrieve provenance record by ID."""
        return self._records.get(provenance_id)

    def exists(self, provenance_id: str) -> bool:
        """Check if provenance ID exists."""
        return provenance_id in self._records

    def list_provenance(self) -> List[ProvenanceRecord]:
        """List all provenance records."""
        return list(self._records.values())

    def clear(self) -> None:
        """Remove all provenance records."""
        self._records.clear()
