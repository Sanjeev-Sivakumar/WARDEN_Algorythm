"""Header and System Status Banner for WARDEN Enterprise Security Operations Center (White & Black Theme)."""

from datetime import datetime, timezone
import textwrap
from typing import Any, Dict, Optional, Tuple
import streamlit as st


def render_header(
    all_layers_ok: bool = True,
    uptime_seconds: float = 0.0,
    total_pillars: int = 11,
    active_agents: int = 3,
    total_transactions: int = 0,
    avg_latency_ms: float = 0.0,
    backend_status: str = "HEALTHY",
    judge_model_ready: bool = True,
) -> None:
    """Render the top executive SOC header banner with real backend health."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if backend_status == "HEALTHY" and all_layers_ok:
        status_html = '<span class="status-badge-ok" style="font-size: 12px; padding: 4px 14px;"><span class="pulse-dot"></span> SYSTEM HEALTHY</span>'
    elif backend_status == "DEGRADED" or not all_layers_ok:
        status_html = '<span class="status-badge-review" style="font-size: 12px; padding: 4px 14px;">⚠ SYSTEM DEGRADED</span>'
    else:
        status_html = '<span class="status-badge-alert" style="font-size: 12px; padding: 4px 14px;">✕ SYSTEM OFFLINE</span>'

    model_badge = (
        '<span style="color: #15803d; font-weight: 800; font-family: monospace;">WARDEN-NeuralJudge-120B [ONLINE]</span>'
        if judge_model_ready
        else '<span style="color: #ca8a04; font-weight: 800; font-family: monospace;">WARDEN Neural Engine [STANDBY]</span>'
    )

    hours = int(uptime_seconds // 3600)
    minutes = int((uptime_seconds % 3600) // 60)
    seconds = int(uptime_seconds % 60)
    uptime_str = f"{hours:02d}h {minutes:02d}m {seconds:02d}s"

    header_html = textwrap.dedent(
        f"""<div class="warden-header">
<div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 14px;">
<div>
<div style="display: flex; align-items: center; gap: 12px;">
<h1 class="warden-title">WARDEN</h1>
<span style="font-size: 11px; color: #000000; font-weight: 900; background: #f1f5f9; padding: 4px 10px; border-radius: 4px; border: 1.5px solid #000000; letter-spacing: 0.8px;">SOC v2.0 COMMAND CENTER</span>
<span style="font-size: 11px; color: #000000; font-weight: 800; background: #ffffff; padding: 4px 8px; border-radius: 4px; border: 1.5px solid #000000;">{total_pillars}-PILLAR RUNTIME GOVERNANCE</span>
</div>
<div class="warden-subtitle">Autonomous AI Agent Security, Multi-Modal Intent Verification &amp; Causal Risk Fusion</div>
</div>
<div style="text-align: right;">
<div style="margin-bottom: 6px;">{status_html}</div>
<div style="font-size: 11px; color: #000000; font-family: 'JetBrains Mono', monospace; font-weight: 700;">
{now_utc} &nbsp;|&nbsp; UPTIME: <span style="color: #000000; font-weight: 900;">{uptime_str}</span>
</div>
<div style="font-size: 11px; color: #475569; margin-top: 3px; font-weight: 600;">
AI Runtime: {model_badge} &nbsp;|&nbsp; Avg Latency: <span style="color: #000000; font-weight: 900;">{avg_latency_ms:.1f} ms</span>
</div>
</div>
</div>
</div>"""
    ).strip()

    st.markdown(header_html, unsafe_allow_html=True)
