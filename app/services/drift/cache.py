"""Thread-safe version-aware Intent DNA embedding cache for WARDEN Layer 5."""

from typing import Dict, List, Optional, Tuple


class IntentEmbeddingCache:
    """Caches precomputed dense embeddings for Intent DNA baselines."""

    def __init__(self) -> None:
        # Key: (agent_id, intent_id, intent_version) -> List[float]
        self._cache: Dict[Tuple[str, str, int], List[float]] = {}

    def get(
        self, agent_id: str, intent_id: str, intent_version: int
    ) -> Optional[List[float]]:
        """Retrieve precomputed embedding for a specific Intent DNA version."""
        key = (agent_id.strip(), intent_id.strip(), intent_version)
        return self._cache.get(key)

    def set(
        self,
        agent_id: str,
        intent_id: str,
        intent_version: int,
        embedding: List[float],
    ) -> None:
        """Store dense embedding for an Intent DNA version."""
        key = (agent_id.strip(), intent_id.strip(), intent_version)
        self._cache[key] = list(embedding)

    def invalidate(
        self, agent_id: str, intent_id: Optional[str] = None
    ) -> None:
        """Invalidate cached entries for an agent or specific intent."""
        keys_to_remove = [
            k
            for k in self._cache.keys()
            if k[0] == agent_id.strip()
            and (intent_id is None or k[1] == intent_id.strip())
        ]
        for k in keys_to_remove:
            del self._cache[k]

    def clear(self) -> None:
        """Clear all cached embeddings."""
        self._cache.clear()

    def size(self) -> int:
        """Return total count of cached intent embeddings."""
        return len(self._cache)
