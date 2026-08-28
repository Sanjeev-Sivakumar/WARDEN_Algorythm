"""Identity and Authority Gate service for WARDEN Layer 1."""

from datetime import datetime, timezone
from typing import Optional, Union
from app.core.logging import get_logger
from app.models.identity import (
    Action,
    AgentStatus,
    AuthorizationReason,
    AuthorizationResult,
    AuthorizeRequest,
)
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry

logger = get_logger("identity_gate")


class IdentityGateService:
    """Deterministic authorization engine implementing deny-by-default governance."""

    def __init__(self, registry: Optional[IAgentRegistry] = None) -> None:
        self.registry: IAgentRegistry = registry or InMemoryAgentRegistry()

    def authorize(
        self, request: Union[Action, AuthorizeRequest]
    ) -> AuthorizationResult:
        """Evaluate agent identity, status, and permissions against the requested action.

        Follows strict deny-by-default sequence:
        1. Validate request structure
        2. Query agent from registry
        3. Check agent existence
        4. Check agent operational status
        5. Check required permission
        """
        now = datetime.now(timezone.utc)
        action_id = getattr(request, "action_id", None)
        agent_id = request.agent_id.strip() if request.agent_id else ""
        action_type = request.action_type.strip().upper() if request.action_type else ""

        # Step 1: Validate Agent ID
        if not agent_id:
            logger.warning("Authorization rejected: Missing or empty agent_id")
            return AuthorizationResult(
                action_id=action_id,
                agent_id="",
                authenticated=False,
                authorized=False,
                reason=AuthorizationReason.INVALID_REQUEST,
                timestamp=now,
                metadata={"error": "Agent ID must be provided and non-empty."},
            )

        # Step 2: Validate Action Type
        if not action_type:
            logger.warning(
                "Authorization rejected for agent %s: Missing or empty action_type",
                agent_id,
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=False,
                authorized=False,
                reason=AuthorizationReason.INVALID_ACTION,
                timestamp=now,
                metadata={"error": "Action type must be provided and non-empty."},
            )

        # Step 3: Query Agent Registry (Deny-by-default on registry failure)
        try:
            agent = self.registry.get_agent(agent_id)
        except Exception as exc:
            logger.error(
                "Registry failure while querying agent %s: %s", agent_id, str(exc)
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=False,
                authorized=False,
                reason=AuthorizationReason.REGISTRY_ERROR,
                timestamp=now,
                metadata={"error": f"Registry failure: {str(exc)}"},
            )

        # Step 4: Verify Agent Existence
        if agent is None:
            logger.info("Authorization denied: Agent %s is not registered", agent_id)
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=False,
                authorized=False,
                reason=AuthorizationReason.UNKNOWN_AGENT,
                timestamp=now,
                metadata={"agent_id": agent_id},
            )

        # Agent is authenticated
        agent_status = agent.status

        # Step 5: Verify Agent Operational Status
        if agent_status == AgentStatus.SUSPENDED:
            logger.info(
                "Authorization denied: Agent %s is currently SUSPENDED", agent_id
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=True,
                authorized=False,
                reason=AuthorizationReason.AGENT_SUSPENDED,
                agent_status=agent_status,
                timestamp=now,
                metadata={"agent_name": agent.agent_name, "role": agent.role},
            )

        if agent_status == AgentStatus.REVOKED:
            logger.warning(
                "Authorization denied: Agent %s is REVOKED", agent_id
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=True,
                authorized=False,
                reason=AuthorizationReason.AGENT_REVOKED,
                agent_status=agent_status,
                timestamp=now,
                metadata={"agent_name": agent.agent_name, "role": agent.role},
            )

        if agent_status != AgentStatus.ACTIVE:
            logger.warning(
                "Authorization denied: Agent %s has invalid status %s",
                agent_id,
                agent_status,
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=True,
                authorized=False,
                reason=AuthorizationReason.INVALID_REQUEST,
                agent_status=agent_status,
                timestamp=now,
                metadata={"status": str(agent_status)},
            )

        # Step 6: Verify Action Permission
        checked_permission = action_type
        if checked_permission in agent.permissions:
            logger.info(
                "Authorization GRANTED for agent %s on action %s",
                agent_id,
                action_type,
            )
            return AuthorizationResult(
                action_id=action_id,
                agent_id=agent_id,
                authenticated=True,
                authorized=True,
                reason=AuthorizationReason.ACTION_AUTHORIZED,
                checked_permission=checked_permission,
                agent_status=agent_status,
                timestamp=now,
                metadata={
                    "agent_name": agent.agent_name,
                    "role": agent.role,
                    "granted_permissions": sorted(list(agent.permissions)),
                },
            )

        # Permission missing -> DENY
        logger.info(
            "Authorization denied: Agent %s lacks permission %s",
            agent_id,
            checked_permission,
        )
        return AuthorizationResult(
            action_id=action_id,
            agent_id=agent_id,
            authenticated=True,
            authorized=False,
            reason=AuthorizationReason.ACTION_NOT_PERMITTED,
            checked_permission=checked_permission,
            agent_status=agent_status,
            timestamp=now,
            metadata={
                "agent_name": agent.agent_name,
                "role": agent.role,
                "granted_permissions": sorted(list(agent.permissions)),
            },
        )
