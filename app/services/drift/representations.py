from typing import Any, Dict, Optional, Union
from app.models.identity import Action
from app.models.intent import IntentDNA


class IntentRepresentationBuilder:
    """Constructs structured, comprehensive textual representations from Intent DNA."""

    @staticmethod
    def build(intent: IntentDNA) -> str:
        """Format an Intent DNA baseline into a standardized textual summary."""
        parts = [f"Objective: {intent.objective.strip()}"]

        if intent.allowed_action_types:
            actions_str = ", ".join(sorted(intent.allowed_action_types))
            parts.append(f"Allowed actions: {actions_str}")

        if intent.allowed_resources:
            resources_str = ", ".join(sorted(intent.allowed_resources))
            parts.append(f"Expected resources: {resources_str}")

        if intent.allowed_counterparties:
            counterparties_str = ", ".join(sorted(intent.allowed_counterparties))
            parts.append(f"Allowed counterparties: {counterparties_str}")

        constraints_parts = []
        if intent.constraints.max_payment_amount is not None:
            constraints_parts.append(
                f"max payment amount {intent.constraints.max_payment_amount}"
            )
        if intent.constraints.currency:
            constraints_parts.append(f"currency {intent.constraints.currency}")

        if constraints_parts:
            parts.append(f"Constraints: {', '.join(constraints_parts)}")

        return ". ".join(parts) + "."


class ActionRepresentationBuilder:
    """Constructs deterministic natural-language representations from proposed Actions."""

    @staticmethod
    def build(action: Any) -> str:
        """Translate a structured action request into descriptive English."""
        if isinstance(action, dict):
            action_type = (action.get("action_type") or "UNKNOWN_ACTION").strip().upper()
            params = action.get("parameters") or {}
            description = (
                action.get("description")
                or params.get("description")
                or action.get("action_description")
                or params.get("action_description")
                or ""
            ).strip()
            amount = action.get("amount") or params.get("amount") or params.get("payment_amount") or ""
            currency = action.get("currency") or params.get("currency") or "INR"
            counterparty = (
                action.get("counterparty")
                or params.get("counterparty")
                or params.get("recipient")
                or params.get("supplier")
                or params.get("vendor")
                or params.get("destination")
                or ""
            )
            invoice = (
                action.get("invoice")
                or params.get("invoice")
                or action.get("invoice_id")
                or params.get("invoice_id")
                or params.get("reference")
                or ""
            )
        else:
            action_type = (getattr(action, "action_type", None) or "UNKNOWN_ACTION").strip().upper()
            params = getattr(action, "parameters", {}) or {}
            description = (
                getattr(action, "description", None)
                or params.get("description")
                or params.get("action_description")
                or ""
            ).strip()
            amount = getattr(action, "amount", None) or params.get("amount") or params.get("payment_amount") or ""
            currency = getattr(action, "currency", None) or params.get("currency") or "INR"
            counterparty = (
                getattr(action, "counterparty", None)
                or params.get("counterparty")
                or params.get("recipient")
                or params.get("supplier")
                or params.get("vendor")
                or params.get("destination")
                or ""
            )
            invoice = (
                getattr(action, "invoice", None)
                or params.get("invoice")
                or params.get("invoice_id")
                or params.get("reference")
                or ""
            )

        # If a meaningful custom action description was provided, use it directly with the action type
        if description:
            return f"{action_type}: {description}".strip()

        # Specialized domain templates for financial operations if no explicit description provided
        if action_type in {"CREATE_PAYMENT", "PAYMENT", "TRANSFER_FUNDS"}:
            desc = f"Create a payment of {currency} {amount}" if amount else "Create a payment"
            if counterparty:
                desc += f" to {counterparty}"
            if invoice:
                desc += f" for invoice {invoice}"
            return desc.strip() + "."

        if action_type in {"READ_INVOICE", "GET_INVOICE", "EXTRACT_INVOICE"}:
            doc = invoice or "document"
            desc = f"Read and inspect invoice {doc}"
            if counterparty:
                desc += f" from supplier {counterparty}"
            return desc.strip() + "."

        if action_type in {"QUERY_BALANCE", "CHECK_BALANCE", "GET_BALANCE"}:
            account = params.get("account") or params.get("account_id") or "financial account"
            return f"Query current balance for {account}."

        if action_type in {"UPDATE_PASSWORD", "CHANGE_PASSWORD", "RESET_CREDENTIALS"}:
            target = params.get("target") or params.get("user") or "employee credentials"
            return f"Reset and change security password and credentials for {target}."

        # Generic action formatter
        param_items = [
            f"{k}: {v}" for k, v in sorted(params.items()) if v is not None
        ]
        param_str = ", ".join(param_items) if param_items else "no parameters"
        return f"Execute action '{action_type}' with parameters: {param_str}."
