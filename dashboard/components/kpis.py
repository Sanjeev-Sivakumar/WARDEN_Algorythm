"""KPI metric cards component for WARDEN Enterprise Security Dashboard (White & Black Theme)."""

import textwrap
from typing import Any, List, Optional, Union
import streamlit as st
from app.models.pipeline import PipelineMetrics
from app.services.session_store import SessionMetrics, TransactionRecord


def render_kpis(
    metrics: Union[PipelineMetrics, SessionMetrics, Any],
    active_agents_count: int = 3,
    history: Optional[List[TransactionRecord]] = None,
) -> None:
    """Render top operational KPI metrics cards across all 11 pillars with calculated trends."""
    if isinstance(metrics, PipelineMetrics):
        total = metrics.total_transactions
        allows = metrics.allowed_transactions
        reviews = metrics.reviewed_transactions
        blocks = metrics.blocked_transactions + metrics.system_errors
        avg_lat = metrics.average_latency_ms
        p95_lat = metrics.p95_latency_ms
        drift_cnt = metrics.semantic_drift_count
        vis_cnt = metrics.visual_tampering_count
        beh_cnt = metrics.behavioral_anomaly_count
        pol_cnt = metrics.policy_blocks
        high_risk_cnt = metrics.high_impact_transactions
    else:
        total = getattr(metrics, "total_actions", 0)
        allows = getattr(metrics, "allow_count", 0)
        reviews = getattr(metrics, "review_count", 0)
        blocks = getattr(metrics, "alert_count", 0)
        avg_lat = getattr(metrics, "average_latency_ms", 0.0)
        p95_lat = getattr(metrics, "p95_latency_ms", 0.0)
        drift_cnt = getattr(metrics, "drift_count", 0)
        vis_cnt = getattr(metrics, "visual_anomaly_count", 0)
        beh_cnt = 0
        pol_cnt = 0
        high_risk_cnt = 0

    trend_blocks_str = ""
    if history and len(history) >= 4:
        half = len(history) // 2
        first_half = history[:half]
        second_half = history[half:]
        
        b1 = sum(1 for r in first_half if r.decision in ("BLOCK", "ALERT"))
        b2 = sum(1 for r in second_half if r.decision in ("BLOCK", "ALERT"))
        if b1 > 0:
            diff_pct = ((b2 - b1) / b1) * 100
            if diff_pct > 0:
                trend_blocks_str = f'<span class="kpi-trend trend-up-red">▲ +{diff_pct:.1f}% vs prev</span>'
            elif diff_pct < 0:
                trend_blocks_str = f'<span class="kpi-trend trend-up-green">▼ {diff_pct:.1f}% vs prev</span>'
            else:
                trend_blocks_str = '<span class="kpi-trend trend-neutral">■ 0% vs prev</span>'
        elif b2 > 0:
            trend_blocks_str = f'<span class="kpi-trend trend-up-red">▲ +{b2} new</span>'
        else:
            trend_blocks_str = '<span class="kpi-trend trend-up-green">✓ 0 threats</span>'

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" title="Total transactions passed through the 11-pillar WARDEN runtime governance pipeline.">
<div class="kpi-title">Transactions Evaluated</div>
<div class="kpi-value">{total:,}</div>
<div class="kpi-sub"><span>All Autonomous Actions</span> <span class="kpi-trend trend-neutral">P1-P11 Active</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c2:
        allow_pct = (allows / total * 100) if total > 0 else 100.0
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" style="border-left: 6px solid #16a34a;" title="Actions passing all 11 security pillars with composite risk < 30.">
<div class="kpi-title">Allowed / Compliant</div>
<div class="kpi-value" style="color: #15803d !important;">{allows:,}</div>
<div class="kpi-sub"><span>Clean Ingress Actions</span> <span class="kpi-trend trend-up-green">{allow_pct:.0f}% of total</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c3:
        review_pct = (reviews / total * 100) if total > 0 else 0.0
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" style="border-left: 6px solid #ca8a04;" title="Actions flagged for security review with 30 <= composite risk < 70.">
<div class="kpi-title">Flagged for Review</div>
<div class="kpi-value" style="color: #854d0e !important;">{reviews:,}</div>
<div class="kpi-sub"><span>Human-in-the-Loop</span> <span class="kpi-trend" style="color: #854d0e;">{review_pct:.0f}% of total</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c4:
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" style="border-left: 6px solid #dc2626;" title="Hard blocked by Identity/Policy or Risk Fusion score >= 70.">
<div class="kpi-title">Blocked / Intercepted</div>
<div class="kpi-value" style="color: #991b1b !important;">{blocks:,}</div>
<div class="kpi-sub"><span>Hard Gate / Risk &ge; 70</span> {trend_blocks_str}</div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='margin-bottom: 8px;'></div>", unsafe_allow_html=True)

    c5, c6, c7, c8 = st.columns(4)

    with c5:
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" title="Average execution latency across all 11 security pillars in milliseconds.">
<div class="kpi-title">Average Latency</div>
<div class="kpi-value" style="color: #0284c7 !important;">{avg_lat:.1f} <span style="font-size: 14px; color: #000000;">ms</span></div>
<div class="kpi-sub"><span>Full 11-Pillar Pipeline</span> <span class="kpi-trend trend-neutral">P50 Speed</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c6:
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" title="95th percentile latency of measured pipeline executions.">
<div class="kpi-title">P95 Pipeline Latency</div>
<div class="kpi-value" style="color: #7c3aed !important;">{p95_lat:.1f} <span style="font-size: 14px; color: #000000;">ms</span></div>
<div class="kpi-sub"><span>95% Under This Threshold</span> <span class="kpi-trend trend-neutral">Tail Latency</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c7:
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" style="border-left: 6px solid #ca8a04;" title="Actions where semantic similarity to declared Intent DNA was below 0.45 (DRIFT) or 0.75 (REVIEW).">
<div class="kpi-title">Semantic Intent Drifts</div>
<div class="kpi-value" style="color: {'#991b1b' if drift_cnt > 0 else '#000000'} !important;">{drift_cnt}</div>
<div class="kpi-sub"><span>MiniLM Vector Triages</span> <span class="kpi-trend" style="color: {'#991b1b' if drift_cnt > 0 else '#15803d'};">{'⚠ Divergent' if drift_cnt > 0 else '✓ Aligned'}</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with c8:
        threat_count = vis_cnt + beh_cnt + pol_cnt
        st.markdown(
            textwrap.dedent(
                f"""<div class="kpi-card" style="border-left: 6px solid #dc2626;" title="Sum of visual prompt injections, behavioral anomalies, and policy blocks.">
<div class="kpi-title">Security Incidents</div>
<div class="kpi-value" style="color: {'#991b1b' if threat_count > 0 else '#000000'} !important;">{threat_count}</div>
<div class="kpi-sub"><span>Vision + Behavior + Policy</span> <span class="kpi-trend" style="color: {'#991b1b' if threat_count > 0 else '#15803d'};">{'✕ Intercepted' if threat_count > 0 else '✓ Clean'}</span></div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )
