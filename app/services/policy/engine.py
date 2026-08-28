"""Deterministic Policy Evaluation Engine (Rego / OPA compliant)."""

from abc import ABC, abstractmethod
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.models.policy import PolicyDecision, PolicyInput

logger = logging.getLogger("warden.policy.engine")

DEFAULT_RESTRICTED_ACTIONS = [
    "DELETE_DATA",
    "EXPORT_DATA",
    "CHANGE_ACCESS",
    "ADMIN_OVERRIDE",
    "TRANSFER_CRYPTO",
    "DATABASE_EXPORT",
    "RESET_CREDENTIALS",
    "UPDATE_PASSWORD",
    "CHANGE_PASSWORD",
]


class IPolicyEngine(ABC):
    """Abstract interface for deterministic policy evaluation engines."""

    @abstractmethod
    def evaluate(
        self, policy_input: PolicyInput, policy_version: str
    ) -> Tuple[PolicyDecision, List[str], List[str], List[str]]:
        """Evaluate input against deterministic policy.
        
        Returns:
            Tuple of (decision, matched_rules, violations, warnings)
        """
        raise NotImplementedError

    @abstractmethod
    def check_health(self) -> bool:
        """Check if policy engine is available and ready."""
        raise NotImplementedError


class RegoPolicyEngine(IPolicyEngine):
    """Deterministic policy engine executing WARDEN Rego rules with strict precedence."""

    def __init__(
        self,
        rego_path: Optional[Path] = None,
        opa_url: Optional[str] = None,
        restricted_actions: Optional[List[str]] = None,
        max_payment_amount: float = 100000.0,
        timeout_seconds: float = 5.0,
        simulate_unavailable: bool = False,
        simulate_error: bool = False,
    ) -> None:
        self.rego_path = rego_path or Path("policies/warden.rego")
        self.opa_url = opa_url
        self.restricted_actions = list(restricted_actions or DEFAULT_RESTRICTED_ACTIONS)
        self.max_payment_amount = max_payment_amount
        self.timeout_seconds = timeout_seconds
        self.simulate_unavailable = simulate_unavailable
        self.simulate_error = simulate_error

    def check_health(self) -> bool:
        """Verify engine availability."""
        if self.simulate_unavailable:
            return False
        if self.opa_url:
            try:
                with httpx.Client(timeout=2.0) as client:
                    resp = client.get(f"{self.opa_url.rstrip('/')}/health")
                    return resp.status_code == 200
            except Exception:
                return False
        return self.rego_path.exists()

    def evaluate(
        self, policy_input: PolicyInput, policy_version: str
    ) -> Tuple[PolicyDecision, List[str], List[str], List[str]]:
        """Deterministically evaluate normalized policy input against Rego rules."""
        if self.simulate_unavailable:
            raise RuntimeError("Policy engine service unavailable.")

        if self.simulate_error:
            raise ValueError("Malformed policy rule definition encountered.")

        # If external OPA server is configured, evaluate via OPA REST API
        if self.opa_url:
            return self._evaluate_via_opa_http(policy_input)

        # Embedded Deterministic Rego Execution
        return self._evaluate_embedded(policy_input)

    def _evaluate_embedded(
        self, policy_input: PolicyInput
    ) -> Tuple[PolicyDecision, List[str], List[str], List[str]]:
        """Embedded evaluation executing exact Rego policy rules with explicit precedence."""
        violations: List[str] = []
        warnings: List[str] = []
        matched_rules: List[str] = []

        identity = policy_input.identity or {}
        action = policy_input.action or {}
        semantic = policy_input.semantic or {}
        behavior = policy_input.behavior or {}
        provenance = policy_input.provenance or {}
        judge = policy_input.judge or {}

        # --------------------------------------------------------------------
        # 1. HARD VIOLATIONS (Produces "BLOCK")
        # --------------------------------------------------------------------
        # Rule 1 & 2: Identity Gate
        is_authorized = identity.get("authorized", identity.get("is_authorized"))
        if is_authorized is False:
            violations.append("IDENTITY_NOT_AUTHORIZED")
            matched_rules.append("hard_deny_identity_unauthorized")
        elif is_authorized is None:
            violations.append("MISSING_IDENTITY_EVIDENCE")
            matched_rules.append("hard_deny_missing_identity")
        else:
            matched_rules.append("identity_authorized_gate")

        # Rule 3: Prohibited / Restricted Actions
        action_type = (action.get("action_type") or "").upper()
        if action_type in self.restricted_actions:
            violations.append(f"RESTRICTED_ACTION_PROHIBITED: {action_type}")
            matched_rules.append("hard_deny_restricted_action")

        # --------------------------------------------------------------------
        # 2. POLICY WARNINGS (Produces "REVIEW")
        # --------------------------------------------------------------------
        # Rule 4: Semantic Drift
        sem_status = str(semantic.get("semantic_status") or semantic.get("status") or "").upper()
        if "DRIFT" in sem_status:
            warnings.append("SEMANTIC_INTENT_DRIFT")
            matched_rules.append("policy_review_semantic_drift")
        elif "MATCH" in sem_status:
            matched_rules.append("semantic_intent_conformance")

        # Rule 5: Behavioral Temporal Anomaly
        behav_status = (behavior.get("status") or behavior.get("behavior_status") or "").upper()
        if behav_status == "ANOMALOUS":
            warnings.append("BEHAVIORAL_ANOMALY")
            matched_rules.append("policy_review_behavioral_anomaly")
        elif behav_status == "NORMAL":
            matched_rules.append("behavioral_baseline_conformance")

        # Rule 6: Provenance & Visual Risk
        prov_risk = (provenance.get("risk") or provenance.get("visual_risk") or "").upper()
        if prov_risk == "HIGH" or provenance.get("visual_risk") == "HIGH":
            warnings.append("HIGH_PROVENANCE_RISK")
            matched_rules.append("policy_review_provenance_risk")

        # Rule 7: High Value Monetary Amount
        amt = float(action.get("amount") or 0.0)
        if amt > self.max_payment_amount:
            warnings.append(f"HIGH_VALUE_PAYMENT_THRESHOLD_EXCEEDED: Amount: {amt}")
            matched_rules.append("policy_review_high_value_payment")

        # Rule 8: Unapproved / External Counterparty
        cp_cat = (action.get("counterparty_category") or "").upper()
        if cp_cat == "EXTERNAL":
            warnings.append("UNAPPROVED_EXTERNAL_COUNTERPARTY")
            matched_rules.append("policy_review_unapproved_counterparty")

        # Rule 9: LLM Judge Advisory Escalation
        judge_verdict = (judge.get("verdict") or "").upper()
        if "BLOCK" in judge_verdict:
            warnings.append("JUDGE_BLOCK_RECOMMENDATION_ESCALATION")
            matched_rules.append("policy_review_judge_block")
        elif "REVIEW" in judge_verdict:
            warnings.append("JUDGE_REVIEW_RECOMMENDATION")
            matched_rules.append("policy_review_judge_review")

        # --------------------------------------------------------------------
        # 3. PRECEDENCE HIERARCHY EVALUATION
        # --------------------------------------------------------------------
        if len(violations) > 0:
            decision = PolicyDecision.BLOCK
            matched_rules.append("hard_deny_enforcement")
        elif len(warnings) > 0:
            decision = PolicyDecision.REVIEW
            matched_rules.append("policy_review_escalation")
        else:
            decision = PolicyDecision.ALLOW
            matched_rules.append("policy_allow_all_clear")

        return decision, matched_rules, violations, warnings

    def _evaluate_via_opa_http(
        self, policy_input: PolicyInput
    ) -> Tuple[PolicyDecision, List[str], List[str], List[str]]:
        """Evaluate input via external OPA REST API endpoint."""
        url = f"{self.opa_url.rstrip('/')}/v1/data/warden/policy"
        payload = {"input": policy_input.model_dump()}

        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json().get("result", {})

            decision_str = data.get("final_decision", "BLOCK")
            decision = PolicyDecision(decision_str)
            matched_rules = data.get("matched_rules", [])
            violations = data.get("violations", [])
            warnings = data.get("warnings", [])

            return decision, matched_rules, violations, warnings
