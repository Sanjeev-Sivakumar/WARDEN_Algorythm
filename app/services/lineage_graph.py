"""Lineage Graph DAG abstraction and in-memory engine for WARDEN Layer 3."""

from abc import ABC, abstractmethod
from collections import deque
from typing import Dict, List, Optional, Set
from app.core.exceptions import WardenValidationError
from app.models.provenance import LineageNode


class ILineageGraph(ABC):
    """Abstract interface for causal lineage DAG storage and traversal."""

    @abstractmethod
    def add_node(self, node: LineageNode) -> LineageNode:
        """Add a new node to the lineage DAG."""
        raise NotImplementedError

    @abstractmethod
    def add_relationship(
        self,
        parent_node_id: str,
        child_node_id: str,
        relationship_type: Optional[str] = "CAUSED",
    ) -> None:
        """Create an explicit causal edge from parent to child with cycle detection."""
        raise NotImplementedError

    @abstractmethod
    def get_node(self, node_id: str) -> Optional[LineageNode]:
        """Retrieve a lineage node by ID."""
        raise NotImplementedError

    @abstractmethod
    def get_parents(self, node_id: str) -> List[LineageNode]:
        """Retrieve immediate parent nodes."""
        raise NotImplementedError

    @abstractmethod
    def get_children(self, node_id: str) -> List[LineageNode]:
        """Retrieve immediate child nodes."""
        raise NotImplementedError

    @abstractmethod
    def get_ancestors(self, node_id: str) -> List[LineageNode]:
        """Retrieve all transitive ancestors in topological/causal order."""
        raise NotImplementedError

    @abstractmethod
    def get_descendants(self, node_id: str) -> List[LineageNode]:
        """Retrieve all transitive downstream descendants."""
        raise NotImplementedError

    @abstractmethod
    def get_transaction_lineage(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve all lineage nodes correlated with a given transaction."""
        raise NotImplementedError

    @abstractmethod
    def get_action_lineage(self, action_node_id: str) -> List[LineageNode]:
        """Retrieve the complete causal chain leading to a specific action node."""
        raise NotImplementedError

    @abstractmethod
    def get_root_nodes(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve root nodes (nodes without parents) for a transaction."""
        raise NotImplementedError

    @abstractmethod
    def get_leaf_nodes(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve leaf nodes (nodes without children) for a transaction."""
        raise NotImplementedError

    @abstractmethod
    def list_nodes(self) -> List[LineageNode]:
        """List all lineage nodes across all transactions."""
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        """Clear all stored nodes and relationships."""
        raise NotImplementedError


class InMemoryLineageGraph(ILineageGraph):
    """Thread-safe in-memory Directed Acyclic Graph (DAG) for causal lineage."""

    def __init__(self) -> None:
        # node_id -> LineageNode
        self._nodes: Dict[str, LineageNode] = {}
        # transaction_id -> Set[node_id]
        self._tx_index: Dict[str, Set[str]] = {}

    def add_node(self, node: LineageNode) -> LineageNode:
        """Insert a lineage node into the graph."""
        if node.node_id in self._nodes:
            raise WardenValidationError(
                f"Lineage node '{node.node_id}' already exists in graph."
            )

        # Verify any initial declared parent nodes exist
        for parent_id in node.parent_node_ids:
            if parent_id not in self._nodes:
                raise WardenValidationError(
                    f"Declared parent node '{parent_id}' does not exist in graph."
                )

        # Store node
        self._nodes[node.node_id] = node.model_copy(deep=True)

        if node.transaction_id not in self._tx_index:
            self._tx_index[node.transaction_id] = set()
        self._tx_index[node.transaction_id].add(node.node_id)

        # Establish parent-child bidirectional references with cycle checks
        for parent_id in list(node.parent_node_ids):
            self._link_parent_child(parent_id, node.node_id)

        return self._nodes[node.node_id]

    def add_relationship(
        self,
        parent_node_id: str,
        child_node_id: str,
        relationship_type: Optional[str] = "CAUSED",
    ) -> None:
        """Link an existing parent node to an existing child node with strict DAG cycle detection."""
        if parent_node_id not in self._nodes:
            raise WardenValidationError(
                f"Cannot create relationship: Parent node '{parent_node_id}' not found."
            )
        if child_node_id not in self._nodes:
            raise WardenValidationError(
                f"Cannot create relationship: Child node '{child_node_id}' not found."
            )

        self._link_parent_child(parent_node_id, child_node_id)

    def _link_parent_child(self, parent_id: str, child_id: str) -> None:
        """Internal helper to connect parent and child with DAG validation."""
        # Invariant 1: Self-reference
        if parent_id == child_id:
            raise WardenValidationError(
                f"Self-referencing relationship rejected: Node '{parent_id}' cannot be its own parent."
            )

        # Invariant 2: Cycle detection
        # If parent_id is already a descendant of child_id, adding parent -> child creates a cycle!
        descendants_of_child = {d.node_id for d in self.get_descendants(child_id)}
        if parent_id in descendants_of_child:
            raise WardenValidationError(
                f"Cycle detected: Adding relationship '{parent_id}' -> '{child_id}' creates a cycle in causal DAG."
            )

        parent_node = self._nodes[parent_id]
        child_node = self._nodes[child_id]

        # Idempotent addition
        if child_id not in parent_node.child_node_ids:
            new_children = list(parent_node.child_node_ids) + [child_id]
            self._nodes[parent_id] = parent_node.model_copy(
                update={"child_node_ids": new_children}
            )

        if parent_id not in child_node.parent_node_ids:
            new_parents = list(child_node.parent_node_ids) + [parent_id]
            self._nodes[child_id] = child_node.model_copy(
                update={"parent_node_ids": new_parents}
            )

    def get_node(self, node_id: str) -> Optional[LineageNode]:
        """Retrieve node by ID."""
        return self._nodes.get(node_id)

    def get_parents(self, node_id: str) -> List[LineageNode]:
        """Retrieve immediate parent nodes."""
        node = self.get_node(node_id)
        if not node:
            return []
        return [self._nodes[p_id] for p_id in node.parent_node_ids if p_id in self._nodes]

    def get_children(self, node_id: str) -> List[LineageNode]:
        """Retrieve immediate child nodes."""
        node = self.get_node(node_id)
        if not node:
            return []
        return [self._nodes[c_id] for c_id in node.child_node_ids if c_id in self._nodes]

    def get_ancestors(self, node_id: str) -> List[LineageNode]:
        """Retrieve all transitive ancestors via BFS traversal."""
        node = self.get_node(node_id)
        if not node:
            return []

        visited: Set[str] = set()
        queue = deque(node.parent_node_ids)
        ancestors: List[LineageNode] = []

        while queue:
            curr_id = queue.popleft()
            if curr_id not in visited and curr_id in self._nodes:
                visited.add(curr_id)
                curr_node = self._nodes[curr_id]
                ancestors.append(curr_node)
                for p_id in curr_node.parent_node_ids:
                    if p_id not in visited:
                        queue.append(p_id)

        # Return ordered from oldest (root) to newest ancestor
        ancestors.sort(key=lambda x: x.timestamp)
        return ancestors

    def get_descendants(self, node_id: str) -> List[LineageNode]:
        """Retrieve all transitive descendants via BFS traversal."""
        node = self.get_node(node_id)
        if not node:
            return []

        visited: Set[str] = set()
        queue = deque(node.child_node_ids)
        descendants: List[LineageNode] = []

        while queue:
            curr_id = queue.popleft()
            if curr_id not in visited and curr_id in self._nodes:
                visited.add(curr_id)
                curr_node = self._nodes[curr_id]
                descendants.append(curr_node)
                for c_id in curr_node.child_node_ids:
                    if c_id not in visited:
                        queue.append(c_id)

        descendants.sort(key=lambda x: x.timestamp)
        return descendants

    def get_transaction_lineage(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve all nodes belonging to a transaction, topologically/temporally ordered."""
        node_ids = self._tx_index.get(transaction_id, set())
        nodes = [self._nodes[nid] for nid in node_ids if nid in self._nodes]
        nodes.sort(key=lambda x: x.timestamp)
        return nodes

    def get_action_lineage(self, action_node_id: str) -> List[LineageNode]:
        """Reconstruct the exact causal chain leading to an action node (roots -> action)."""
        action_node = self.get_node(action_node_id)
        if not action_node:
            raise WardenValidationError(
                f"Action lineage error: Node '{action_node_id}' not found."
            )

        ancestors = self.get_ancestors(action_node_id)
        causal_chain = ancestors + [action_node]
        return causal_chain

    def get_root_nodes(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve root nodes (nodes with 0 parents) in a transaction."""
        tx_nodes = self.get_transaction_lineage(transaction_id)
        return [n for n in tx_nodes if len(n.parent_node_ids) == 0]

    def get_leaf_nodes(self, transaction_id: str) -> List[LineageNode]:
        """Retrieve leaf nodes (nodes with 0 children) in a transaction."""
        tx_nodes = self.get_transaction_lineage(transaction_id)
        return [n for n in tx_nodes if len(n.child_node_ids) == 0]

    def list_nodes(self) -> List[LineageNode]:
        """Return all nodes in the graph."""
        return list(self._nodes.values())

    def clear(self) -> None:
        """Clear all graph state."""
        self._nodes.clear()
        self._tx_index.clear()
