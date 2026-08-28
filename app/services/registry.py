"""Agent Registry interface and in-memory store for WARDEN Layer 1."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Set, Union
from app.core.exceptions import WardenError
from app.models.identity import Agent, AgentStatus


class RegistryError(WardenError):
    """Exception raised when an agent registry operation fails."""


class IAgentRegistry(ABC):
    """Abstract interface for agent identity and authority storage."""

    @abstractmethod
    def register_agent(self, agent: Agent) -> Agent:
        """Register a new agent or overwrite existing agent."""
        raise NotImplementedError

    @abstractmethod
    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Retrieve an agent by its unique identifier."""
        raise NotImplementedError

    @abstractmethod
    def exists(self, agent_id: str) -> bool:
        """Check whether an agent exists in the registry."""
        raise NotImplementedError

    @abstractmethod
    def update_status(self, agent_id: str, status: AgentStatus) -> Agent:
        """Update the operational status of an agent."""
        raise NotImplementedError

    @abstractmethod
    def update_permissions(
        self, agent_id: str, permissions: Union[Set[str], List[str]]
    ) -> Agent:
        """Update permissions granted to an agent."""
        raise NotImplementedError

    @abstractmethod
    def list_agents(self) -> List[Agent]:
        """Retrieve all registered agents."""
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        """Clear all registered agents."""
        raise NotImplementedError


class InMemoryAgentRegistry(IAgentRegistry):
    """In-memory implementation of IAgentRegistry with pre-configured seed data."""

    def __init__(self, seed_defaults: bool = True) -> None:
        self._agents: Dict[str, Agent] = {}
        if seed_defaults:
            self._seed_default_agents()

    def _seed_default_agents(self) -> None:
        """Initialize registry with baseline agents for testing and governance."""
        default_agents = [
            Agent(
                agent_id="PROCUREMENT-001",
                agent_name="Procurement Agent",
                role="procurement",
                status=AgentStatus.ACTIVE,
                permissions={"READ_INVOICE", "CREATE_PAYMENT", "VIEW_BALANCE"},
                metadata={"department": "Procurement", "tier": "Tier-1"},
            ),
            Agent(
                agent_id="SUPPORT-001",
                agent_name="Customer Support Agent",
                role="support",
                status=AgentStatus.ACTIVE,
                permissions={"READ_CUSTOMER", "VIEW_PAYMENT_STATUS"},
                metadata={"department": "Support", "tier": "Tier-3"},
            ),
            Agent(
                agent_id="FINANCE-001",
                agent_name="Finance Operations Agent",
                role="finance",
                status=AgentStatus.ACTIVE,
                permissions={
                    "READ_BALANCE",
                    "CREATE_PAYMENT",
                    "APPROVE_PAYMENT",
                    "VIEW_PAYMENT_STATUS",
                },
                metadata={"department": "Treasury", "tier": "Tier-1"},
            ),
        ]
        for agent in default_agents:
            self.register_agent(agent)

    def register_agent(self, agent: Agent) -> Agent:
        """Register or update an agent in the in-memory store."""
        self._agents[agent.agent_id] = agent
        return agent

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Retrieve an agent by ID."""
        return self._agents.get(agent_id)

    def exists(self, agent_id: str) -> bool:
        """Check if an agent ID exists."""
        return agent_id in self._agents

    def update_status(self, agent_id: str, status: AgentStatus) -> Agent:
        """Update the operational status of an agent."""
        agent = self.get_agent(agent_id)
        if not agent:
            raise RegistryError(f"Cannot update status. Agent '{agent_id}' not found.")
        updated_agent = agent.model_copy(update={"status": status})
        self._agents[agent_id] = updated_agent
        return updated_agent

    def update_permissions(
        self, agent_id: str, permissions: Union[Set[str], List[str]]
    ) -> Agent:
        """Update permissions granted to an agent."""
        agent = self.get_agent(agent_id)
        if not agent:
            raise RegistryError(
                f"Cannot update permissions. Agent '{agent_id}' not found."
            )
        updated_agent = agent.model_copy(
            update={"permissions": set(permissions)}
        )
        self._agents[agent_id] = updated_agent
        return updated_agent

    def list_agents(self) -> List[Agent]:
        """Return all registered agents."""
        return list(self._agents.values())

    def clear(self) -> None:
        """Remove all agents from the store."""
        self._agents.clear()
