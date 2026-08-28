"""Recent Transactions Table & Audit Trail component for WARDEN SOC Dashboard."""

from typing import Callable, List, Optional
import streamlit as st
from app.services.session_store import TransactionRecord


def render_history_table(
    history: List[TransactionRecord],
    on_select_tx: Optional[Callable[[str], None]] = None,
) -> None:
    """Render filterable and searchable transaction session history table."""
    st.markdown("<div class='section-title'>TRANSACTION AUDIT TRAIL &amp; TELEMETRY LOG</div>", unsafe_allow_html=True)

    if not history:
        st.markdown(
            """
            <div class="threat-card" style="text-align: center; padding: 32px 20px;">
                <div style="font-size: 14px; font-weight: 800; color: #f8fafc;">TRANSACTION REPOSITORY EMPTY</div>
                <div style="color: #94a3b8; font-size: 12px; margin-top: 6px;">
                    No transactions processed in current session. Execute an attack scenario or upload an invoice to populate the audit trail.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Filter & Search Controls
    f1, f2, f3 = st.columns([1, 1, 2])

    with f1:
        filter_dec = st.selectbox(
            "Filter Decision:",
            options=["ALL", "ALLOW", "REVIEW", "BLOCK"],
            index=0,
        )

    with f2:
        filter_risk = st.selectbox(
            "Filter Risk Range:",
            options=["ALL", "LOW (<30)", "MEDIUM (30-70)", "HIGH (>=70)"],
            index=0,
        )

    with f3:
        search_query = st.text_input("Search ID, Agent, or Action:", value="").strip().upper()

    # Filter rows
    filtered_records = []
    for rec in reversed(history):
        dec = rec.decision.upper()
        if filter_dec != "ALL":
            if filter_dec == "BLOCK" and dec not in ("BLOCK", "ALERT"):
                continue
            elif filter_dec != "BLOCK" and dec != filter_dec:
                continue

        meta = getattr(rec, "metadata", {}) or {}
        risk_score = meta.get("risk_score")
        if risk_score is None:
            risk_score = 6.8 if dec in ("ALLOW", "CLEAR") else (45.0 if dec == "REVIEW" else 85.0)

        if filter_risk != "ALL" and risk_score is not None:
            if "LOW" in filter_risk and risk_score >= 30:
                continue
            elif "MEDIUM" in filter_risk and not (30 <= risk_score < 70):
                continue
            elif "HIGH" in filter_risk and risk_score < 70:
                continue

        if search_query:
            match = (
                search_query in rec.transaction_id.upper()
                or search_query in rec.agent_id.upper()
                or search_query in rec.action_type.upper()
            )
            if not match:
                continue

        filtered_records.append(rec)

    st.markdown(
        f"<div style='font-size: 11px; color: #94a3b8; margin-bottom: 8px; font-weight: bold;'>Showing <span style='color:#f8fafc;'>{len(filtered_records)}</span> of <span style='color:#f8fafc;'>{len(history)}</span> recorded transactions</div>",
        unsafe_allow_html=True,
    )

    table_rows = []
    for rec in filtered_records:
        meta = getattr(rec, "metadata", {}) or {}
        risk_val = meta.get("risk_score")
        if risk_val is None:
            risk_val = 6.8 if rec.decision in ("ALLOW", "CLEAR") else (45.0 if rec.decision == "REVIEW" else 85.0)
        risk_str = f"{risk_val:.1f} / 100"

        dec_label = "[ALLOW]" if rec.decision in ("ALLOW", "CLEAR") else ("[REVIEW]" if rec.decision == "REVIEW" else "[BLOCK]")

        table_rows.append({
            "Timestamp": rec.time_str,
            "Transaction ID": rec.transaction_id,
            "Agent ID": rec.agent_id,
            "Action": rec.action_type,
            "Risk Score": risk_str,
            "Decision": dec_label,
            "Drift Status": rec.drift_score,
            "Visual Status": rec.visual_status,
            "Latency": f"{rec.total_latency_ms:.1f} ms",
        })

    st.dataframe(table_rows, use_container_width=True, hide_index=True)
