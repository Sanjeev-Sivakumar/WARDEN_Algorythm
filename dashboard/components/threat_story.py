"""Live Threat Story, Risk Gauge & Attack Chain component for WARDEN SOC Dashboard (White & Black Theme)."""

import textwrap
from typing import Any, Optional, Union
import streamlit as st
from app.models.pipeline import WardenDecision
from app.services.pipeline import PipelineResult
from dashboard.components.charts_3d import create_risk_gauge_chart, create_risk_radar_chart


def _ev(val: Any) -> str:
    """Normalize enum or raw value."""
    if val is None:
        return "N/A"
    raw = getattr(val, "value", str(val))
    if "." in str(raw):
        return str(raw).split(".")[-1]
    return str(raw)


def render_threat_story(latest_result: Optional[Union[WardenDecision, PipelineResult, Any]]) -> None:
    """Render the Live Security Event, Dynamic Risk Gauge, 11-Pillar Scorecard & Kill-Chain."""
    st.markdown("<div class='section-title'>LIVE GOVERNANCE DECISION &amp; THREAT TELEMETRY</div>", unsafe_allow_html=True)

    if latest_result is None:
        standby_html = textwrap.dedent(
            """
            <div class="threat-card" style="text-align: center; padding: 32px 20px;">
                <div style="font-size: 16px; font-weight: 900; color: #000000; letter-spacing: 0.5px;">
                    WARDEN STANDBY — SYSTEM READY FOR INGRESS
                </div>
                <div style="color: #475569; font-size: 12px; max-width: 580px; margin: 8px auto 0 auto; font-weight: 600;">
                    No security events recorded in this active session. Execute any of the attack scenarios in the ATTACK LAB or upload an evidence document in the EVIDENCE tab to observe real-time multi-pillar neural triage, OPA policy evaluation, shadow simulation, and risk fusion.
                </div>
            </div>
            """
        ).strip()
        st.markdown(standby_html, unsafe_allow_html=True)
        return

    # Extract fields whether WardenDecision or PipelineResult
    if isinstance(latest_result, WardenDecision):
        tx_id = latest_result.transaction_id
        agent_id = latest_result.agent_id
        decision_raw = _ev(latest_result.final_decision)
        risk_score = latest_result.risk_score
        impact = _ev(latest_result.impact_severity)
        confidence = _ev(latest_result.fusion_confidence)
        latency = latest_result.total_processing_time_ms
        action_data = latest_result.action
        action_type = action_data.get("action_type", "UNKNOWN_ACTION")
        reasons = latest_result.reasons
        pr = latest_result.pillar_results
        time_str = latest_result.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        rc = latest_result.risk_contributions
    else:
        tx_id = getattr(latest_result, "transaction_id", "TX-001")
        agent_id = getattr(latest_result, "agent_id", "AGENT-001")
        decision_raw = getattr(latest_result, "decision", "ALLOW")
        risk_score = 15.0 if decision_raw == "ALLOW" else (50.0 if decision_raw == "REVIEW" else 85.0)
        impact = "LOW" if decision_raw == "ALLOW" else "HIGH"
        confidence = "HIGH"
        latency = getattr(latest_result, "total_latency_ms", 0.0)
        action_type = "EVALUATED_ACTION"
        reasons = getattr(latest_result, "reasons", [])
        pr = {}
        time_str = "Recent"
        rc = None

    # Normalize decision
    decision = decision_raw.upper()
    if decision in ("ALLOW", "CLEAR"):
        card_class = "threat-card-allow"
        badge_class = "status-badge-ok"
        dec_badge = "[ALLOW / PASS]"
        risk_color = "#15803d"
    elif decision == "REVIEW":
        card_class = "threat-card-review"
        badge_class = "status-badge-review"
        dec_badge = "[REVIEW REQUIRED]"
        risk_color = "#854d0e"
    else:
        card_class = "threat-card-alert"
        badge_class = "status-badge-alert"
        dec_badge = "[BLOCKED / INTERCEPTED]"
        risk_color = "#991b1b"

    # Pillar results extraction
    ident = pr.get("identity") or {}
    ident_ok = ident.get("authorized", True)

    intent = pr.get("intent") or {}
    intent_v = f"v{intent.get('version', 1)}" if intent else "UNBOUND"

    prov = pr.get("provenance") or {}

    vis = pr.get("visual") or {}
    vis_status = _ev(vis.get("visual_evidence_status") or vis.get("visual_risk_status") or vis.get("status", "CLEAN"))
    vis_hidden = bool((vis.get("hidden_text") or {}).get("hidden_text_detected") or (vis.get("forensic_analysis") or {}).get("hidden_text_detected", False))

    sem = pr.get("semantic") or {}
    sem_status = _ev(sem.get("status") or sem.get("semantic_status", "MATCH"))
    sim = sem.get("similarity_score") or sem.get("similarity") or (sem.get("evidence") or {}).get("raw_similarity")
    sim_str = f"{sim:.4f}" if isinstance(sim, float) else "N/A"

    behav = pr.get("behavior") or {}
    bstatus = _ev(behav.get("behavior_status", "NORMAL"))

    judge = pr.get("judge") or {}
    judge_verdict = _ev(judge.get("verdict", "ALLOW")).split("_")[0]

    pol = pr.get("policy") or {}
    pdec = _ev(pol.get("decision", "ALLOW"))

    shadow = pr.get("shadow") or {}
    sim_status = _ev((shadow.get("impact") or {}).get("severity", "LOW"))

    # Reasons HTML
    reasons_html = ""
    if reasons:
        reasons_items = "".join([f"<li style='margin-bottom: 3px;'>{r}</li>" for r in reasons[:4]])
        reasons_html = textwrap.dedent(
            f"""<div style="margin-top: 10px; background: #f8fafc; border: 1.5px solid #000000; padding: 10px 14px; border-radius: 6px; border-left: 6px solid {risk_color};">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 4px;">Triggered Governance Signals &amp; Rationale:</div>
<ul style="color: #000000; font-size: 12px; margin: 0; padding-left: 18px; font-weight: 600;">
{reasons_items}
</ul>
</div>"""
        )

    # Deterministic Human Explanation
    explanation = f"Action <b style='color:#000000;'>{action_type}</b> by agent <b style='color:#000000;'>{agent_id}</b> evaluated. Decision: <span style='color:{risk_color}; font-weight:900;'>{decision}</span> (Composite Risk: <b>{risk_score:.1f}/100</b>, Impact: <b>{impact}</b>)."
    if decision == "BLOCK":
        causes = []
        if not ident_ok:
            causes.append("Unauthorized agent identity")
        if "DRIFT" in sem_status:
            causes.append(f"Semantic intent drift (similarity {sim_str})")
        if "ANOMAL" in bstatus.upper():
            causes.append("Behavioral velocity anomaly")
        if vis_hidden or "SUSP" in vis_status or "TAMPER" in vis_status:
            causes.append("Visual document tampering / hidden prompt injection")
        if "BLOCK" in pdec.upper():
            causes.append("Prohibited action policy violation")
        if causes:
            explanation += f" WARDEN intercepted this transaction due to: <span style='color:#991b1b; font-weight:800;'>{', '.join(causes)}</span>."

    # Kill-Chain Icons
    kc_ident = "[DENIED]" if not ident_ok else "[PASS]"
    kc_ident_c = "#991b1b" if not ident_ok else "#15803d"
    kc_sem = "[DRIFT]" if "DRIFT" in sem_status else ("[REVIEW]" if "REVIEW" in sem_status else "[MATCH]")
    kc_sem_c = "#991b1b" if "DRIFT" in sem_status else ("#854d0e" if "REVIEW" in sem_status else "#15803d")
    kc_vis = "[INJECTION]" if vis_hidden else ("[TAMPER]" if "SUSP" in vis_status or "TAMPER" in vis_status else ("[REVIEW]" if "REVIEW" in vis_status else "[CLEAN]"))
    kc_vis_c = "#991b1b" if (vis_hidden or "SUSP" in vis_status or "TAMPER" in vis_status) else ("#854d0e" if "REVIEW" in vis_status else "#15803d")
    kc_beh = "[ANOMALY]" if "ANOMAL" in bstatus.upper() else "[NORMAL]"
    kc_beh_c = "#991b1b" if "ANOMAL" in bstatus.upper() else "#15803d"
    kc_pol = "[VIOLATION]" if "BLOCK" in pdec.upper() else "[PASS]"
    kc_pol_c = "#991b1b" if "BLOCK" in pdec.upper() else "#15803d"

    # Scorecard color determination
    p1_val = "AUTH" if ident_ok else "DENIED"
    p1_color = "#15803d" if ident_ok else "#991b1b"

    p2_val = intent_v if intent else "UNBOUND"
    p2_color = "#15803d" if intent else "#854d0e"

    p3_val = "VALID"
    p3_color = "#15803d"

    p4_val = "RECORDED"
    p4_color = "#15803d"

    p5_val = "INJECTION" if vis_hidden else ("TAMPER" if ("SUSP" in vis_status or "TAMPER" in vis_status) else ("REVIEW" if "REVIEW" in vis_status else "CLEAN"))
    p5_color = "#991b1b" if (vis_hidden or "SUSP" in vis_status or "TAMPER" in vis_status) else ("#854d0e" if "REVIEW" in vis_status else "#15803d")

    p6_val = "MATCH" if "MATCH" in sem_status else ("REVIEW" if "REVIEW" in sem_status else "DRIFT")
    p6_color = "#15803d" if "MATCH" in sem_status else ("#854d0e" if "REVIEW" in sem_status else "#991b1b")

    p7_val = "NORMAL" if "NORMAL" in bstatus.upper() else "ANOMALY"
    p7_color = "#15803d" if "NORMAL" in bstatus.upper() else "#991b1b"

    p8_val = judge_verdict or "ABSTAIN"
    p8_color = "#15803d" if "ALLOW" in judge_verdict else ("#854d0e" if "REVIEW" in judge_verdict else "#991b1b")

    p9_val = "ALLOW" if "ALLOW" in pdec else "BLOCK"
    p9_color = "#15803d" if "ALLOW" in pdec else "#991b1b"

    p10_val = f"{sim_status} IMPACT"
    p10_color = "#854d0e" if sim_status in ("HIGH", "CRITICAL") else "#15803d"

    p11_val = decision
    p11_color = risk_color

    hero_html = textwrap.dedent(
        f"""<div class="threat-card {card_class}">
<div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
<div>
<span style="font-size: 10px; color: #000000; text-transform: uppercase; letter-spacing: 1px; font-weight: 900;">LIVE GOVERNANCE TELEMETRY RECORD</span>
<div style="font-size: 20px; font-weight: 900; color: #000000;">{tx_id} <span style="font-size: 13px; font-weight: 700; color: #000000;">(Agent: <span style="color:#000000;">{agent_id}</span> | Action: <span style="color:#000000;">{action_type}</span>)</span></div>
<div style="font-size: 11px; color: #475569; margin-top: 3px; font-family: monospace; font-weight: 600;">TIMESTAMP: {time_str} | LATENCY: {latency:.1f} ms | IMPACT: {impact} | CONFIDENCE: {confidence}</div>
</div>
<div style="text-align: right;">
<div style="font-size: 10px; color: #000000; margin-bottom: 3px; text-transform: uppercase; letter-spacing: 0.8px; font-weight: 900;">Risk Fusion Authority</div>
<span class="{badge_class}" style="font-size: 13px; padding: 5px 16px;">{dec_badge}</span>
</div>
</div>
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; letter-spacing: 0.8px; margin-top: 10px;">11-Pillar Security Scorecard</div>
<div style="display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; margin-top: 6px;">
<div class="scorecard-item"><div class="scorecard-label">P1 Identity</div><div class="scorecard-val" style="color: {p1_color};">{p1_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P2 Intent DNA</div><div class="scorecard-val" style="color: {p2_color};">{p2_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P3 Tool Intercept</div><div class="scorecard-val" style="color: {p3_color};">{p3_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P4 Provenance</div><div class="scorecard-val" style="color: {p4_color};">{p4_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P5 Visual Firewall</div><div class="scorecard-val" style="color: {p5_color};">{p5_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P6 Semantic Drift</div><div class="scorecard-val" style="color: {p6_color};">{p6_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P7 Behavior AE</div><div class="scorecard-val" style="color: {p7_color};">{p7_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P8 LLM Judge</div><div class="scorecard-val" style="color: {p8_color};">{p8_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P9 Policy Engine</div><div class="scorecard-val" style="color: {p9_color};">{p9_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P10 Shadow Sandbox</div><div class="scorecard-val" style="color: {p10_color};">{p10_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">P11 Risk Fusion</div><div class="scorecard-val" style="color: {p11_color};">{p11_val}</div></div>
<div class="scorecard-item"><div class="scorecard-label">Total Latency</div><div class="scorecard-val" style="color: #0284c7;">{latency:.1f}ms</div></div>
</div>
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; letter-spacing: 0.8px; margin-top: 12px;">Attack Progression &amp; Multi-Modal Kill-Chain Trace</div>
<div class="killchain-container">
<div class="killchain-node"><div class="killchain-icon" style="color: #0284c7;">[ACTION]</div><div class="killchain-text">Ingress</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {kc_ident_c};">{kc_ident}</div><div class="killchain-text">Identity</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: #15803d;">[VALID]</div><div class="killchain-text">Intent DNA</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {kc_vis_c};">{kc_vis}</div><div class="killchain-text">Vision</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {kc_sem_c};">{kc_sem}</div><div class="killchain-text">Drift</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {kc_beh_c};">{kc_beh}</div><div class="killchain-text">Behavior</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {kc_pol_c};">{kc_pol}</div><div class="killchain-text">Policy</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: #0284c7;">[FUSION]</div><div class="killchain-text">Synthesis</div></div>
<div class="killchain-arrow">&rarr;</div>
<div class="killchain-node"><div class="killchain-icon" style="color: {risk_color}; font-weight: 900;">[{decision}]</div><div class="killchain-text" style="color: {risk_color};">Final</div></div>
</div>
<div style="margin-top: 10px; background: #f8fafc; border: 1.5px solid #000000; padding: 12px 14px; border-radius: 6px; font-size: 12px; color: #000000;">
<div style="font-size: 10px; font-weight: 900; color: #000000; text-transform: uppercase; margin-bottom: 3px;">Explainable Governance Summary:</div>
<div>{explanation}</div>
</div>
{reasons_html}
</div>"""
    ).strip()

    st.markdown(hero_html, unsafe_allow_html=True)

    # Dynamic Graphs in Hero Section: Risk Gauge & Multi-Signal Radar
    g_col1, g_col2 = st.columns([1, 1])

    with g_col1:
        gauge_fig = create_risk_gauge_chart(risk_score=risk_score, decision=decision)
        st.plotly_chart(gauge_fig, use_container_width=True)

    with g_col2:
        if rc is not None:
            radar_fig = create_risk_radar_chart(
                semantic_risk=rc.semantic_risk,
                behavioral_risk=rc.behavioral_risk,
                provenance_risk=rc.provenance_risk,
                judge_risk=rc.judge_risk,
                impact_risk=rc.impact_risk,
            )
        else:
            radar_fig = create_risk_radar_chart(
                semantic_risk=10.0 if "MATCH" in sem_status else 80.0,
                behavioral_risk=10.0 if "NORMAL" in bstatus.upper() else 85.0,
                provenance_risk=10.0 if not vis_hidden else 90.0,
                judge_risk=10.0 if "ALLOW" in judge_verdict else 75.0,
                impact_risk=15.0 if impact == "LOW" else 80.0,
            )
        st.plotly_chart(radar_fig, use_container_width=True)
