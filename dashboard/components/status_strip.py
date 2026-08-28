"""Live Security Status Strip component for WARDEN SOC Dashboard (White & Black Theme)."""

import textwrap
import streamlit as st


def render_status_strip(
    pipeline_healthy: bool = True,
    active_agents_count: int = 3,
    total_actions_count: int = 0,
    security_events_count: int = 0,
    p95_latency_ms: float = 0.0,
    system_errors_count: int = 0,
    active_mode: str = "SOC COMMAND",
) -> None:
    """Render compact, real-time security telemetry strip."""
    health_status = (
        '<span style="color: #15803d; font-weight: 900;"><span class="pulse-dot"></span> PIPELINE HEALTHY</span>'
        if pipeline_healthy
        else '<span style="color: #ca8a04; font-weight: 900;">⚠ PIPELINE ATTENTION</span>'
    )

    strip_html = textwrap.dedent(
        f"""<div class="status-strip">
<div class="status-strip-item">
{health_status}
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span>AGENTS MONITORED:</span>
<span class="status-strip-val">{active_agents_count}</span>
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span>ACTIONS EVALUATED:</span>
<span class="status-strip-val">{total_actions_count:,}</span>
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span>SECURITY EVENTS:</span>
<span class="status-strip-val" style="color: {'#b91c1c' if security_events_count > 0 else '#15803d'};">{security_events_count}</span>
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span>P95 LATENCY:</span>
<span class="status-strip-val">{p95_latency_ms:.1f} ms</span>
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span>SYSTEM ERRORS:</span>
<span class="status-strip-val" style="color: {'#b91c1c' if system_errors_count > 0 else '#15803d'};">{system_errors_count}</span>
</div>
<div style="color: #000000; font-weight: 900;">│</div>
<div class="status-strip-item">
<span style="font-size: 10px; color: #000000; background: #f1f5f9; padding: 2px 8px; border-radius: 4px; border: 1.5px solid #000000; font-weight: 900;">{active_mode.upper()}</span>
</div>
</div>"""
    ).strip()

    st.markdown(strip_html, unsafe_allow_html=True)
