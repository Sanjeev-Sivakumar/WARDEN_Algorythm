"""Deep-dive forensic transaction inspector component for WARDEN Dashboard (White & Black Theme)."""

import textwrap
from typing import Any, Optional
import streamlit as st
from app.models.pipeline import WardenDecision


def _ev(val: Any) -> str:
    """Normalize enum or raw value."""
    if val is None:
        return "N/A"
    raw = getattr(val, "value", str(val))
    if "." in str(raw):
        return str(raw).split(".")[-1]
    return str(raw)


def render_transaction_detail(decision: Optional[WardenDecision]) -> None:
    """Render deep forensic breakdown for an individual transaction across all 11 pillars."""
    st.markdown("<div class='section-title'>FORENSIC TRANSACTION INSPECTOR &amp; RISK CONTRIBUTIONS</div>", unsafe_allow_html=True)

    if decision is None:
        st.markdown(
            """
            <div class="threat-card" style="text-align: center; padding: 28px 16px;">
                <div style="font-size: 13px; font-weight: 800; color: #000000;">NO TRANSACTION SELECTED</div>
                <div style="color: #475569; font-size: 11px; margin-top: 4px; font-weight: 600;">
                    Execute an attack scenario or select a transaction from the audit trail for deep forensic inspection.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    pr = decision.pillar_results
    dec_str = _ev(decision.final_decision)
    dec_color = "#15803d" if dec_str == "ALLOW" else ("#854d0e" if dec_str == "REVIEW" else "#991b1b")

    # Section 1 & 2: Overview & Identity
    col1, col2 = st.columns(2)

    with col1:
        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; padding: 14px; border-radius: 8px; border: 1.5px solid #000000; font-size: 12px; color: #000000;">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 6px;">1. Transaction Telemetry</div>
<div><span style="color: #475569; font-weight: bold;">Transaction ID:</span> <span style="font-family: monospace; color: #000000; font-weight: 900;">{decision.transaction_id}</span></div>
<div><span style="color: #475569; font-weight: bold;">Agent ID:</span> <span style="color: #000000; font-weight: 900;">{decision.agent_id}</span></div>
<div><span style="color: #475569; font-weight: bold;">Decision:</span> <span style="color: {dec_color}; font-weight: 900;">[{dec_str}]</span></div>
<div><span style="color: #475569; font-weight: bold;">Composite Risk:</span> <span style="color: {dec_color}; font-weight: 900;">{decision.risk_score:.1f} / 100</span></div>
<div><span style="color: #475569; font-weight: bold;">Impact Severity:</span> <span style="color: #000000; font-weight: 900;">{_ev(decision.impact_severity)}</span></div>
<div><span style="color: #475569; font-weight: bold;">Total Latency:</span> <span style="color: #0284c7; font-weight: 900;">{decision.total_processing_time_ms:.1f} ms</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with col2:
        ident = pr.get("identity") or {}
        auth_ok = ident.get("authorized", True)
        reason_str = _ev(ident.get("reason", "ACTION_AUTHORIZED"))
        intent = pr.get("intent") or {}
        intent_id = intent.get("intent_id", "N/A")
        intent_v = intent.get("version", 1)

        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; padding: 14px; border-radius: 8px; border: 1.5px solid #000000; font-size: 12px; color: #000000;">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 6px;">2. Identity &amp; Intent DNA</div>
<div><span style="color: #475569; font-weight: bold;">Authority Gate:</span> <span style="color: {'#15803d' if auth_ok else '#991b1b'}; font-weight: 900;">{'[AUTHORIZED]' if auth_ok else '[REJECTED]'}</span></div>
<div><span style="color: #475569; font-weight: bold;">Gate Reason:</span> <span style="font-family: monospace; color: #000000; font-weight: 800;">{reason_str}</span></div>
<div><span style="color: #475569; font-weight: bold;">Active Intent:</span> <span style="color: #000000; font-weight: 800;">{intent_id} (v{intent_v})</span></div>
<div><span style="color: #475569; font-weight: bold;">Lineage ID:</span> <span style="font-family: monospace; color: #475569; font-weight: 800;">{decision.lineage_id}</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)

    # Section 3: Transparent Risk Contributions Breakdown (Pillar 11 Risk Fusion)
    rc = decision.risk_contributions
    if rc is not None:
        st.markdown("<div style='font-size: 11px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 6px;'>3. Transparent Risk Contributions (Pillar 11 Multi-Signal Risk Fusion)</div>", unsafe_allow_html=True)

        def _rc_bar(label: str, val: float) -> str:
            bar_color = "#dc2626" if val >= 70 else ("#ca8a04" if val >= 30 else "#16a34a")
            return textwrap.dedent(
                f"""<div style="margin-bottom: 6px;">
<div style="display: flex; justify-content: space-between; font-size: 10px; margin-bottom: 2px;">
<span style="color: #000000; font-weight: 800;">{label}</span>
<span style="color: {bar_color}; font-weight: 900;">{val:.1f} pts</span>
</div>
<div style="background: #f1f5f9; border-radius: 3px; height: 6px; overflow: hidden; border: 1px solid #000000;">
<div style="background: {bar_color}; width: {val}%; height: 100%;"></div>
</div>
</div>"""
            ).strip()

        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; padding: 14px; border-radius: 8px; border: 1.5px solid #000000;">
{_rc_bar("Semantic Intent Drift Contribution", rc.semantic_risk)}
{_rc_bar("Behavioral Velocity Anomaly Contribution", rc.behavioral_risk)}
{_rc_bar("Visual / Provenance Tampering Contribution", rc.provenance_risk)}
{_rc_bar("LLM Contextual Judge Reasoning Contribution", rc.judge_risk)}
{_rc_bar("Shadow Simulated Impact Severity Contribution", rc.impact_risk)}
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)

    # Section 4 & 5: Policy & Shadow Ledger
    col3, col4 = st.columns(2)

    with col3:
        pol = pr.get("policy") or {}
        pdec = _ev(pol.get("decision", "ALLOW"))
        violations = pol.get("violations") or pol.get("triggered_rules") or []
        viol_str = ", ".join([_ev(v) for v in violations]) if violations else "None (Clean Policy Evaluation)"

        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; padding: 14px; border-radius: 8px; border: 1.5px solid #000000; font-size: 12px; color: #000000;">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 6px;'>4. Pillar 9: Deterministic Policy Engine (OPA/Rego)</div>
<div><span style="color: #475569; font-weight: bold;">Policy Decision:</span> <span style="color: {'#15803d' if pdec == 'ALLOW' else '#991b1b'}; font-weight: 900;">[{pdec}]</span></div>
<div style="margin-top: 4px;"><span style="color: #475569; font-weight: bold;">Violations:</span> <span style="color: {'#991b1b' if violations else '#15803d'}; font-weight: 800;">{viol_str}</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with col4:
        shadow = pr.get("shadow") or {}
        sev = _ev((shadow.get("impact") or {}).get("severity", "LOW"))
        delta = (shadow.get("impact") or {}).get("financial_delta", 0.0)

        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; padding: 14px; border-radius: 8px; border: 1.5px solid #000000; font-size: 12px; color: #000000;">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 6px;">5. Pillar 10: Shadow Ledger Sandbox</div>
<div><span style="color: #475569; font-weight: bold;">Consequence Impact:</span> <span style="color: {'#991b1b' if sev in ('HIGH', 'CRITICAL') else '#15803d'}; font-weight: 900;">[{sev} SEVERITY]</span></div>
<div><span style="color: #475569; font-weight: bold;">Simulated Delta:</span> <span style="color: #000000; font-family: monospace; font-weight: 900;">INR {delta:,.2f}</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )
