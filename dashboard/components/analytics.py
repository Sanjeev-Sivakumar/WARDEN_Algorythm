"""Telemetry Analytics and Timeline event stream for WARDEN Dashboard (White & Black Theme)."""

from typing import List
import streamlit as st
from app.models.events import WardenEvent
from app.services.session_store import SessionMetrics, TransactionRecord


def render_analytics(metrics: SessionMetrics, history: List[TransactionRecord], events: List[WardenEvent]) -> None:
    """Render real-time security event log stream."""
    st.markdown("<div class='section-title'>REAL-TIME EVENT INGRESS STREAM</div>", unsafe_allow_html=True)

    recent_events = events[-15:] if events else []
    if not recent_events:
        st.markdown(
            """
            <div class="event-log-container" style="text-align: center; color: #475569; padding: 24px; font-weight: 700;">
                No security events logged in current session.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        events_html = ""
        for ev in reversed(recent_events):
            layer_name = ev.layer.value if hasattr(ev.layer, "value") else str(ev.layer)
            time_str = ev.timestamp.strftime("%H:%M:%S")
            etype = ev.event_type.value if hasattr(ev.event_type, "value") else str(ev.event_type)
            status_color = "#15803d" if ev.status in ("SUCCESS", "MATCH", "NORMAL") else ("#854d0e" if ev.status == "FLAGGED" else "#991b1b")

            events_html += f"""
            <div class="event-row">
                <div>
                    <span style="color: #475569; font-weight: bold;">[{time_str}]</span>
                    <span style="color: #000000; font-weight: 900; margin-left: 6px;">[{layer_name.replace('layer_', '').upper()}]</span>
                    <span style="color: #000000; margin-left: 6px; font-weight: 700;">{etype}</span>
                </div>
                <div>
                    <span style="color: {status_color}; font-weight: 900;">[{ev.status}]</span>
                    <span style="color: #475569; margin-left: 8px; font-weight: 600;">({ev.agent_id})</span>
                </div>
            </div>
            """
        st.markdown(
            f"""
            <div class="event-log-container">
                {events_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
