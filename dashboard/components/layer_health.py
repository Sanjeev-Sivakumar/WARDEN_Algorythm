"""Layer Health and Architecture status component for WARDEN Dashboard (White & Black Theme)."""

import textwrap
from typing import Any, Dict, Optional, Tuple
import streamlit as st
from app.cli.health_checks import run_all_checks
from app.core.config import get_settings


def render_layer_health(pipeline: Any = None, health: Optional[Dict[str, Tuple[bool, str]]] = None) -> None:
    """Render the 11-pillar health grid and safe ML/AI model status cards."""
    st.markdown("<div class='section-title'>11-PILLAR ARCHITECTURE HEALTH &amp; SUBSYSTEM READINESS</div>", unsafe_allow_html=True)

    if pipeline is not None:
        checks = run_all_checks(pipeline)
    elif health is not None:
        checks = health
    else:
        from app.cli.commands import get_pipeline
        checks = run_all_checks(get_pipeline())

    c1, c2, c3, c4 = st.columns(4)
    cols = [c1, c2, c3, c4]

    for idx, (layer_name, (is_ok, details)) in enumerate(checks.items()):
        col = cols[idx % 4]

        if is_ok is True:
            status_color = "#15803d"
            status_text = "[HEALTHY]"
            border_c = "#000000"
        elif is_ok is None:
            status_color = "#854d0e"
            status_text = "[DEGRADED]"
            border_c = "#ca8a04"
        else:
            status_color = "#991b1b"
            status_text = "[OFFLINE]"
            border_c = "#dc2626"

        clean_details = details.replace("GROQ_API_KEY", "WARDEN_AI_KEY").replace("Groq", "WARDEN Neural Engine")

        with col:
            st.markdown(
                textwrap.dedent(
                    f"""<div style="background: #ffffff; border: 1.5px solid {border_c}; border-radius: 6px; padding: 12px 14px; margin-bottom: 8px; min-height: 85px;">
<div style="font-size: 11px; font-weight: 900; color: #000000;">{layer_name}</div>
<div style="font-size: 10px; color: #475569; margin: 3px 0 5px 0; font-weight: 600;">{clean_details}</div>
<div style="color: {status_color}; font-size: 10px; font-weight: 900; font-family: monospace;">{status_text}</div>
</div>"""
                ).strip(),
                unsafe_allow_html=True,
            )

    st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)
    st.markdown("<div class='section-title'>EMBEDDED ML / AI MODEL SUBSYSTEMS</div>", unsafe_allow_html=True)

    settings = get_settings()
    judge_status = "[ONLINE / 120B REASONING ENGINE]" if settings.groq_api_key else "[STANDBY]"
    judge_color = "#15803d" if settings.groq_api_key else "#854d0e"

    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(
            textwrap.dedent(
                """<div style="background: #ffffff; border: 1.5px solid #000000; border-radius: 6px; padding: 14px;">
<div style="font-size: 10px; color: #000000; text-transform: uppercase; font-weight: 800;">Pillar 6: Dense Vector Embedding Engine</div>
<div style="font-size: 13px; font-weight: 900; color: #000000; margin: 3px 0;">all-MiniLM-L6-v2</div>
<div style="font-size: 10px; color: #15803d; font-weight: 900; font-family: monospace;">[LOCAL / 384-DIM EMBEDDINGS]</div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with m2:
        st.markdown(
            textwrap.dedent(
                """<div style="background: #ffffff; border: 1.5px solid #000000; border-radius: 6px; padding: 14px;">
<div style="font-size: 10px; color: #000000; text-transform: uppercase; font-weight: 800;">Pillar 7: Behavioral Anomaly Autoencoder</div>
<div style="font-size: 13px; font-weight: 900; color: #000000; margin: 3px 0;">Deep Autoencoder (PyTorch)</div>
<div style="font-size: 10px; color: #15803d; font-weight: 900; font-family: monospace;">[RECONSTRUCTION ERROR / MSE]</div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )

    with m3:
        st.markdown(
            textwrap.dedent(
                f"""<div style="background: #ffffff; border: 1.5px solid #000000; border-radius: 6px; padding: 14px;">
<div style="font-size: 10px; color: #000000; text-transform: uppercase; font-weight: 800;">Pillar 8: Contextual Reasoning Judge</div>
<div style="font-size: 13px; font-weight: 900; color: #000000; margin: 3px 0;">WARDEN-NeuralJudge-120B</div>
<div style="font-size: 10px; color: {judge_color}; font-weight: 900; font-family: monospace;">{judge_status}</div>
</div>"""
            ).strip(),
            unsafe_allow_html=True,
        )
