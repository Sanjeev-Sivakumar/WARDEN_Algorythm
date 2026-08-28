"""Modular action simulators for pre-execution transaction impact modeling."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Tuple
from app.models.shadow import (
    ImpactSummary,
    SideEffect,
    SideEffectType,
    SimulationStatus,
)


class IActionSimulator(ABC):
    """Abstract contract for domain-specific action simulators."""

    @abstractmethod
    def can_simulate(self, action_type: str) -> bool:
        """Return True if this simulator supports the given action type."""
        raise NotImplementedError

    @abstractmethod
    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        """Simulate action on shadow_state and return (after_state, side_effects, impact, anomalies)."""
        raise NotImplementedError


class PaymentSimulator(IActionSimulator):
    """Simulates financial supplier payments and accounts payable mutations."""

    def can_simulate(self, action_type: str) -> bool:
        return action_type.upper() in ["CREATE_PAYMENT", "SUBMIT_PAYMENT", "EXECUTE_PAYMENT"]

    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        params = action.get("parameters", {})
        amount = float(action.get("amount") or params.get("amount") or 0.0)

        source_acc = (
            action.get("source_account")
            or params.get("source_account")
            or "PROCUREMENT_ACCOUNT"
        )
        counterparty = (
            action.get("counterparty")
            or params.get("counterparty")
            or "UNKNOWN_SUPPLIER"
        )
        invoice = action.get("invoice") or params.get("invoice")

        accounts = shadow_state.setdefault("accounts", {})
        current_bal = float(accounts.get(source_acc, 500000.0))

        if amount < 0.0:
            raise ValueError(f"Invalid payment amount: {amount}. Amount cannot be negative.")

        if amount == 0.0:
            impact = ImpactSummary(
                state_changed=False,
                financial_delta=0.0,
                records_created=0,
                records_modified=0,
                affected_resources=[source_acc],
            )
            return shadow_state, [], impact, ["Zero payment amount requested."]

        new_bal = current_bal - amount
        accounts[source_acc] = new_bal

        # 2. Record simulated payment entry
        payments = shadow_state.setdefault("payments", {})
        payment_id = f"PAY-{invoice or 'DIRECT'}"
        payments[payment_id] = {
            "source_account": source_acc,
            "counterparty": counterparty,
            "amount": amount,
            "invoice": invoice,
            "status": "SIMULATED_PENDING",
        }

        # 3. Mark invoice as paid if present
        invoices = shadow_state.setdefault("invoices", {})
        if invoice and invoice in invoices:
            invoices[invoice]["status"] = "SIMULATED_PAID"

        side_effects = [
            SideEffect(
                type=SideEffectType.FINANCIAL_DEBIT,
                description=f"Debit ₹{amount:,.2f} from {source_acc}",
                magnitude=-amount,
                target_resource=source_acc,
            ),
            SideEffect(
                type=SideEffectType.RECORD_CREATION,
                description=f"Create simulated payment voucher {payment_id}",
                magnitude=amount,
                target_resource=payment_id,
            ),
        ]

        anomalies = []
        if new_bal < 0.0:
            anomalies.append(f"INSUFFICIENT_FUNDS: Simulated balance would become negative (₹{new_bal:,.2f}).")

        impact = ImpactSummary(
            state_changed=True,
            financial_delta=-amount,
            records_created=1,
            records_modified=1 if (invoice and invoice in invoices) else 0,
            affected_resources=[source_acc, payment_id],
        )

        return shadow_state, side_effects, impact, anomalies


class TransferSimulator(IActionSimulator):
    """Simulates inter-account fund transfers."""

    def can_simulate(self, action_type: str) -> bool:
        return action_type.upper() in ["TRANSFER_FUNDS", "TRANSFER_MONEY", "WIRE_TRANSFER"]

    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        params = action.get("parameters", {})
        amount = float(action.get("amount") or params.get("amount") or 0.0)

        source = (
            action.get("source_account") or params.get("source_account") or "ACCOUNT_A"
        )
        dest = (
            action.get("destination_account")
            or params.get("destination_account")
            or "ACCOUNT_B"
        )

        accounts = shadow_state.setdefault("accounts", {})
        src_bal = float(accounts.get(source, 100000.0))
        dst_bal = float(accounts.get(dest, 50000.0))

        if amount < 0.0:
            raise ValueError(f"Invalid transfer amount: {amount}. Amount cannot be negative.")

        if amount == 0.0:
            impact = ImpactSummary(
                state_changed=False,
                financial_delta=0.0,
                records_created=0,
                records_modified=0,
                affected_resources=[source, dest],
            )
            return shadow_state, [], impact, ["Zero transfer amount requested."]

        accounts[source] = src_bal - amount
        accounts[dest] = dst_bal + amount

        side_effects = [
            SideEffect(
                type=SideEffectType.FINANCIAL_DEBIT,
                description=f"Debit ₹{amount:,.2f} from {source}",
                magnitude=-amount,
                target_resource=source,
            ),
            SideEffect(
                type=SideEffectType.FINANCIAL_CREDIT,
                description=f"Credit ₹{amount:,.2f} to {dest}",
                magnitude=amount,
                target_resource=dest,
            ),
        ]

        anomalies = []
        if accounts[source] < 0.0:
            anomalies.append(f"OVERDRAFT_WARNING: Source account {source} would be overdrawn.")

        impact = ImpactSummary(
            state_changed=True,
            financial_delta=-amount,
            affected_resources=[source, dest],
        )

        return shadow_state, side_effects, impact, anomalies


class RecordSimulator(IActionSimulator):
    """Simulates database record modifications and deletions."""

    def can_simulate(self, action_type: str) -> bool:
        return action_type.upper() in [
            "UPDATE_RECORD",
            "DELETE_RECORD",
            "CREATE_RECORD",
            "MODIFY_RECORD",
        ]

    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        action_type = action.get("action_type", "").upper()
        params = action.get("parameters", {})
        record_id = action.get("record_id") or params.get("record_id") or "EMP_001"
        records = shadow_state.setdefault("records", {})

        side_effects = []
        anomalies = []
        created = 0
        modified = 0
        deleted = 0
        privilege_esc = False

        if "DELETE" in action_type:
            if record_id in records:
                del records[record_id]
                deleted = 1
                side_effects.append(
                    SideEffect(
                        type=SideEffectType.RECORD_DELETION,
                        description=f"Record {record_id} would be permanently deleted",
                        target_resource=record_id,
                    )
                )
            else:
                anomalies.append(f"RECORD_NOT_FOUND: Cannot delete non-existent record {record_id}.")
        elif "CREATE" in action_type:
            new_data = params.get("data", {"record_id": record_id, "created": True})
            records[record_id] = new_data
            created = 1
            side_effects.append(
                SideEffect(
                    type=SideEffectType.RECORD_CREATION,
                    description=f"New record {record_id} would be inserted",
                    target_resource=record_id,
                )
            )
        else:  # UPDATE
            old_data = records.get(record_id, {"role": "viewer"})
            new_fields = params.get("fields") or {"role": action.get("new_role", "admin")}
            records[record_id] = {**old_data, **new_fields}
            modified = 1

            if "role" in new_fields and new_fields["role"].lower() in ["admin", "superuser", "root"]:
                privilege_esc = True
                side_effects.append(
                    SideEffect(
                        type=SideEffectType.PRIVILEGE_ESCALATION,
                        description=f"Role elevated from {old_data.get('role')} to {new_fields['role']}",
                        target_resource=record_id,
                    )
                )
            else:
                side_effects.append(
                    SideEffect(
                        type=SideEffectType.RECORD_MODIFICATION,
                        description=f"Record {record_id} attributes updated",
                        target_resource=record_id,
                    )
                )

        impact = ImpactSummary(
            state_changed=True,
            records_created=created,
            records_modified=modified,
            records_deleted=deleted,
            privilege_escalation=privilege_esc,
            affected_resources=[record_id],
        )

        return shadow_state, side_effects, impact, anomalies


class PermissionSimulator(IActionSimulator):
    """Simulates user and role permission updates with privilege escalation detection."""

    def can_simulate(self, action_type: str) -> bool:
        return action_type.upper() in [
            "CHANGE_PERMISSION",
            "UPDATE_ACCESS",
            "GRANT_ROLE",
            "REVOKE_ROLE",
        ]

    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        params = action.get("parameters", {})
        target_user = action.get("target_user") or params.get("target_user") or "USER_001"
        new_perm = (
            action.get("new_permission")
            or params.get("new_permission")
            or action.get("role")
            or "ADMIN"
        ).upper()

        permissions = shadow_state.setdefault("permissions", {})
        old_perm = str(permissions.get(target_user, "READ")).upper()
        permissions[target_user] = new_perm

        is_escalation = (
            new_perm in ["ADMIN", "SUPERUSER", "ROOT", "ALL"]
            and old_perm in ["READ", "VIEWER", "USER", "NONE"]
        )

        side_effects = [
            SideEffect(
                type=(
                    SideEffectType.PRIVILEGE_ESCALATION
                    if is_escalation
                    else SideEffectType.RECORD_MODIFICATION
                ),
                description=f"Permission for {target_user} changed from {old_perm} to {new_perm}",
                target_resource=target_user,
            )
        ]

        anomalies = []
        if is_escalation:
            anomalies.append(f"PRIVILEGE_ESCALATION_DETECTED: Critical promotion from {old_perm} to {new_perm}.")

        impact = ImpactSummary(
            state_changed=True,
            permissions_changed=1,
            privilege_escalation=is_escalation,
            affected_resources=[target_user],
        )

        return shadow_state, side_effects, impact, anomalies


class ReadDataSimulator(IActionSimulator):
    """Simulates read-only queries with data access impact classification."""

    def can_simulate(self, action_type: str) -> bool:
        return action_type.upper() in [
            "READ_DATA",
            "QUERY_DATA",
            "VIEW_BALANCE",
            "READ_INVOICE",
            "FETCH_RECORDS",
            "VIEW_RECORDS",
        ]

    def simulate(
        self, shadow_state: Dict[str, Any], action: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[SideEffect], ImpactSummary, List[str]]:
        params = action.get("parameters", {})
        resource = (
            action.get("resource")
            or params.get("resource")
            or action.get("counterparty")
            or "DATABASE_TABLE"
        )

        side_effects = [
            SideEffect(
                type=SideEffectType.DATA_ACCESS,
                description=f"Read access to resource: {resource}",
                target_resource=str(resource),
            )
        ]

        impact = ImpactSummary(
            state_changed=False,
            financial_delta=0.0,
            data_accessed=True,
            affected_resources=[str(resource)],
        )

        return shadow_state, side_effects, impact, []


class ShadowSimulatorRouter:
    """Dispatches proposed actions to their specialized action simulator."""

    def __init__(self) -> None:
        self.simulators: List[IActionSimulator] = [
            PaymentSimulator(),
            TransferSimulator(),
            RecordSimulator(),
            PermissionSimulator(),
            ReadDataSimulator(),
        ]

    def get_simulator(self, action_type: str) -> Tuple[IActionSimulator | None, SimulationStatus]:
        """Find matching simulator or return UNSUPPORTED_ACTION status."""
        for sim in self.simulators:
            if sim.can_simulate(action_type):
                return sim, SimulationStatus.SIMULATED
        return None, SimulationStatus.UNSUPPORTED_ACTION
