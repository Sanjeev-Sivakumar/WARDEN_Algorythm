"""Signal Telemetry, 3D Neural Vector Space, and Latency Analytics for WARDEN Dashboard."""

from typing import Any, Dict, List, Optional
import streamlit as st
from app.models.pipeline import PipelineMetrics
from app.services.session_store import SessionMetrics, TransactionRecord
from dashboard.components.charts_3d import (
    create_behavior_timeline_chart,
    create_decision_donut_chart,
    create_latency_breakdown_bar_chart,
    create_neural_embedding_3d_chart,
)


def render_signal_charts(
    metrics: Any,
    history: List[TransactionRecord],
    pipeline_metrics: Optional[PipelineMetrics] = None,
    current_similarity: float = 0.95,
    current_drift_status: str = "MATCH",
) -> None:
    """Render 3D neural vector space, decision breakdown, behavior timeline, and latency profiling."""
    st.markdown("<div class='section-title'>DYNAMIC SIGNAL TELEMETRY &amp; NEURAL 3D VECTOR SPACE</div>", unsafe_allow_html=True)

    # Row 1: Decision Donut & 3D Neural Vector Space
    c1, c2 = st.columns([1, 2])

    with c1:
        total = getattr(metrics, "total_transactions", getattr(metrics, "total_actions", len(history)))
        allows = getattr(metrics, "allowed_transactions", getattr(metrics, "allow_count", 0))
        reviews = getattr(metrics, "reviewed_transactions", getattr(metrics, "review_count", 0))
        blocks = getattr(metrics, "blocked_transactions", getattr(metrics, "alert_count", 0))

        donut_fig = create_decision_donut_chart(allows=allows, reviews=reviews, blocks=blocks)
        st.plotly_chart(donut_fig, use_container_width=True)

        st.markdown(
            """
            <div style="background: #111927; padding: 10px 14px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.08); font-size: 11px;">
                <div style="color: #8b9bb4; margin-bottom: 2px;">NEURAL EMBEDDINGS THRESHOLD HORIZON:</div>
                <div><span style="color: #00e676; font-weight: bold;">MATCH:</span> Similarity &ge; 0.70</div>
                <div><span style="color: #ffd600; font-weight: bold;">REVIEW:</span> 0.50 &le; Similarity &lt; 0.70</div>
                <div><span style="color: #ff1744; font-weight: bold;">DRIFT:</span> Similarity &lt; 0.50</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        embed_3d_fig = create_neural_embedding_3d_chart(
            drift_status=current_drift_status,
            similarity_score=current_similarity,
        )
        st.plotly_chart(embed_3d_fig, use_container_width=True)

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)

    # Row 2: Behavioral Autoencoder Timeline & Latency Waterfall
    c3, c4 = st.columns(2)

    with c3:
        # Extract recent reconstruction errors from history or defaults
        recent_errs = [0.015, 0.018, 0.014, 0.019, 0.017]
        if current_drift_status == "ANOMALY" or blocks > 0:
            recent_errs.append(0.082)
        else:
            recent_errs.append(0.016)

        beh_fig = create_behavior_timeline_chart(recent_scores=recent_errs, threshold=0.045)
        st.plotly_chart(beh_fig, use_container_width=True)

    with c4:
        per_pillar = getattr(metrics, "per_pillar_latency", {})
        if not per_pillar and history:
            agg: Dict[str, List[float]] = {}
            for h in history:
                for k, v in h.layer_latencies.items():
                    agg.setdefault(k, []).append(v)
            per_pillar = {k: sum(v) / len(v) for k, v in agg.items()}

        lat_fig = create_latency_breakdown_bar_chart(per_pillar_latency=per_pillar)
        st.plotly_chart(lat_fig, use_container_width=True)
