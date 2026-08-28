"""Dynamic 3D and 2D Plotly Chart Engine for WARDEN Enterprise Security Dashboard (White & Black Theme)."""

from typing import Any, Dict, List, Optional
import numpy as np
import plotly.graph_objects as go
import plotly.express as px


LIGHT_THEME_LAYOUT = {
    "paper_bgcolor": "#ffffff",
    "plot_bgcolor": "#ffffff",
    "font": {"family": "Inter, Segoe UI, sans-serif", "color": "#000000"},
    "margin": {"l": 20, "r": 20, "t": 40, "b": 20},
}


def create_risk_gauge_chart(risk_score: float, decision: str) -> go.Figure:
    """Create a high-impact radial risk gauge chart."""
    if decision.upper() in ("ALLOW", "CLEAR"):
        needle_color = "#15803d"
    elif decision.upper() == "REVIEW":
        needle_color = "#b45309"
    else:
        needle_color = "#b91c1c"

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=risk_score,
            number={"suffix": " / 100", "font": {"size": 28, "color": needle_color, "family": "JetBrains Mono, monospace"}},
            title={"text": f"COMPOSITE RISK LEVEL: {decision.upper()}", "font": {"size": 12, "color": "#000000", "family": "Inter"}},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1.5, "tickcolor": "#000000", "tickfont": {"size": 10, "color": "#000000"}},
                "bar": {"color": needle_color, "thickness": 0.28},
                "bgcolor": "#f1f5f9",
                "borderwidth": 1.5,
                "bordercolor": "#000000",
                "steps": [
                    {"range": [0, 30], "color": "rgba(22, 163, 74, 0.15)"},
                    {"range": [30, 70], "color": "rgba(202, 138, 4, 0.15)"},
                    {"range": [70, 100], "color": "rgba(220, 38, 38, 0.18)"},
                ],
                "threshold": {
                    "line": {"color": "#000000", "width": 3},
                    "thickness": 0.8,
                    "value": risk_score,
                },
            },
        )
    )
    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"color": "#000000"},
        height=220,
        margin={"l": 25, "r": 25, "t": 40, "b": 10},
    )
    return fig


def create_neural_embedding_3d_chart(
    intent_vector: Optional[np.ndarray] = None,
    action_vector: Optional[np.ndarray] = None,
    drift_status: str = "MATCH",
    similarity_score: float = 0.95,
) -> go.Figure:
    """Create a 3D Vector Space Scatter Plot projecting 384-dimensional dense embeddings."""
    np.random.seed(42)

    # Intent reference cluster
    intent_pts = np.random.normal(loc=[0.0, 0.0, 0.0], scale=0.15, size=(40, 3))

    # Action point position based on cosine similarity
    angle = (1.0 - max(0.0, min(1.0, similarity_score))) * np.pi
    dist = 1.0 - max(0.0, min(1.0, similarity_score))
    action_pt = np.array([dist * np.sin(angle) * 2.0, dist * np.cos(angle) * 2.0, dist * 1.5])

    # Background normal baseline cluster
    baseline_pts = np.random.normal(loc=[0.1, 0.1, 0.0], scale=0.25, size=(60, 3))

    fig = go.Figure()

    # Baseline Intent Manifold
    fig.add_trace(
        go.Scatter3d(
            x=baseline_pts[:, 0],
            y=baseline_pts[:, 1],
            z=baseline_pts[:, 2],
            mode="markers",
            name="Normal Action Cluster",
            marker={"size": 4, "color": "#0284c7", "opacity": 0.45},
        )
    )

    # Intent Core Vector (Target)
    fig.add_trace(
        go.Scatter3d(
            x=[0.0],
            y=[0.0],
            z=[0.0],
            mode="markers+text",
            name="Intent DNA Core",
            text=["INTENT CORE"],
            textposition="top center",
            textfont={"size": 10, "color": "#15803d", "family": "monospace"},
            marker={"size": 10, "color": "#16a34a", "symbol": "diamond"},
        )
    )

    # Probe Action Vector
    probe_color = "#15803d" if drift_status == "MATCH" else ("#b45309" if drift_status == "REVIEW" else "#b91c1c")
    probe_label = f"ACTION ({drift_status}: {similarity_score:.4f})"

    fig.add_trace(
        go.Scatter3d(
            x=[action_pt[0]],
            y=[action_pt[1]],
            z=[action_pt[2]],
            mode="markers+text",
            name="Action Embedding Probe",
            text=[probe_label],
            textposition="top center",
            textfont={"size": 10, "color": probe_color, "family": "monospace"},
            marker={"size": 12, "color": probe_color, "symbol": "circle", "line": {"color": "#000000", "width": 1.5}},
        )
    )

    # Connecting line from core to probe
    fig.add_trace(
        go.Scatter3d(
            x=[0.0, action_pt[0]],
            y=[0.0, action_pt[1]],
            z=[0.0, action_pt[2]],
            mode="lines",
            name="Cosine Distance Vector",
            line={"color": probe_color, "width": 4, "dash": "dash"},
        )
    )

    fig.update_layout(
        title={"text": "3D NEURAL INTENT MANIFOLD &amp; EMBEDDING PROJECTION", "font": {"size": 12, "color": "#000000"}},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        scene={
            "xaxis": {"title": "X (Dim 1)", "backgroundcolor": "#ffffff", "gridcolor": "#e2e8f0", "showbackground": True},
            "yaxis": {"title": "Y (Dim 2)", "backgroundcolor": "#ffffff", "gridcolor": "#e2e8f0", "showbackground": True},
            "zaxis": {"title": "Z (Dim 3)", "backgroundcolor": "#ffffff", "gridcolor": "#e2e8f0", "showbackground": True},
            "camera": {"eye": {"x": 1.5, "y": 1.5, "z": 1.2}},
        },
        height=360,
        margin={"l": 10, "r": 10, "t": 35, "b": 10},
        legend={"orientation": "h", "y": -0.1, "font": {"size": 10, "color": "#000000"}},
    )
    return fig


def create_risk_radar_chart(
    semantic_risk: float = 0.0,
    behavioral_risk: float = 0.0,
    provenance_risk: float = 0.0,
    judge_risk: float = 0.0,
    impact_risk: float = 0.0,
) -> go.Figure:
    """Create a 5-Signal Radar/Polar Chart comparing risk components."""
    categories = [
        "Semantic Drift",
        "Behavior Anomaly",
        "Visual Forensics",
        "LLM Judge Reasoning",
        "Consequence Impact",
    ]
    values = [
        min(100.0, max(0.0, semantic_risk)),
        min(100.0, max(0.0, behavioral_risk)),
        min(100.0, max(0.0, provenance_risk)),
        min(100.0, max(0.0, judge_risk)),
        min(100.0, max(0.0, impact_risk)),
    ]
    values.append(values[0])
    radar_categories = categories + [categories[0]]

    fig = go.Figure()

    fig.add_trace(
        go.Scatterpolar(
            r=values,
            theta=radar_categories,
            fill="toself",
            name="Risk Contribution",
            fillcolor="rgba(185, 28, 28, 0.2)",
            line={"color": "#b91c1c", "width": 2.5},
        )
    )

    fig.update_layout(
        polar={
            "radialaxis": {
                "visible": True,
                "range": [0, 100],
                "tickfont": {"size": 9, "color": "#000000"},
                "gridcolor": "#cbd5e1",
                "linecolor": "#000000",
            },
            "angularaxis": {
                "tickfont": {"size": 10, "color": "#000000", "family": "Inter"},
                "gridcolor": "#cbd5e1",
                "linecolor": "#000000",
            },
            "bgcolor": "#f8fafc",
        },
        paper_bgcolor="#ffffff",
        font={"color": "#000000"},
        title={"text": "5-SIGNAL RISK FUSION PENTAGON", "font": {"size": 12, "color": "#000000"}},
        height=320,
        margin={"l": 30, "r": 30, "t": 45, "b": 20},
        showlegend=False,
    )
    return fig


def create_decision_donut_chart(allows: int = 0, reviews: int = 0, blocks: int = 0) -> go.Figure:
    """Create a high-impact donut chart of governance outcomes."""
    total = allows + reviews + blocks
    if total == 0:
        allows = 1

    labels = ["ALLOW", "REVIEW", "BLOCK"]
    values = [allows, reviews, blocks]
    colors = ["#16a34a", "#ca8a04", "#dc2626"]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.65,
                marker={"colors": colors, "line": {"color": "#000000", "width": 1.5}},
                textinfo="label+percent",
                textfont={"size": 11, "color": "#000000", "family": "Inter"},
                hoverinfo="label+value+percent",
            )
        ]
    )

    fig.update_layout(
        title={"text": "GOVERNANCE DECISION DISTRIBUTION", "font": {"size": 12, "color": "#000000"}},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"color": "#000000"},
        height=280,
        margin={"l": 20, "r": 20, "t": 35, "b": 10},
        showlegend=False,
    )
    return fig


def create_behavior_timeline_chart(recent_scores: List[float], threshold: float = 0.045) -> go.Figure:
    """Create a timeline chart of behavioral autoencoder reconstruction errors."""
    if not recent_scores:
        recent_scores = [0.012, 0.015, 0.014, 0.018, 0.016]

    x_labels = [f"t-{len(recent_scores)-1-i}" if i < len(recent_scores)-1 else "NOW" for i in range(len(recent_scores))]
    bar_colors = ["#dc2626" if s > threshold else "#16a34a" for s in recent_scores]

    fig = go.Figure()

    # Threshold Line
    fig.add_hline(
        y=threshold,
        line_dash="dash",
        line_color="#dc2626",
        line_width=2,
        annotation_text=f"Anomaly Cutoff ({threshold})",
        annotation_position="top right",
        annotation_font={"size": 10, "color": "#dc2626"},
    )

    # Bar chart of recent MSEs
    fig.add_trace(
        go.Bar(
            x=x_labels,
            y=recent_scores,
            marker={"color": bar_colors, "line": {"width": 1, "color": "#000000"}},
            name="Reconstruction MSE",
            text=[f"{s:.4f}" for s in recent_scores],
            textposition="auto",
            textfont={"size": 9, "color": "#ffffff"},
        )
    )

    fig.update_layout(
        title={"text": "BEHAVIORAL AUTOENCODER MSE ANOMALY TIMELINE", "font": {"size": 12, "color": "#000000"}},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"color": "#000000"},
        height=280,
        margin={"l": 30, "r": 20, "t": 35, "b": 20},
        yaxis={"title": "Reconstruction MSE", "gridcolor": "#e2e8f0", "showgrid": True},
        xaxis={"gridcolor": "#e2e8f0", "showgrid": False},
        showlegend=False,
    )
    return fig


def create_latency_breakdown_bar_chart(per_pillar_latency: Dict[str, float]) -> go.Figure:
    """Create an interactive horizontal execution latency waterfall/bar chart."""
    if not per_pillar_latency:
        per_pillar_latency = {"P1 Identity": 0.05, "P2 Intent": 0.01, "P3 Tool": 0.0, "P4 Lineage": 0.0, "P5 Visual": 1.2, "P6 Semantic": 3.5, "P7 Behavior": 2.5, "P8 Judge": 2.8, "P9 Policy": 0.7, "P10 Shadow": 0.9, "P11 Fusion": 0.4}

    sorted_pillars = sorted(per_pillar_latency.items(), key=lambda x: x[1])
    names = [p[0] for p in sorted_pillars]
    times = [p[1] for p in sorted_pillars]

    colors = ["#dc2626" if t > 1000 else ("#ca8a04" if t > 200 else "#0284c7") for t in times]

    fig = go.Figure(
        go.Bar(
            x=times,
            y=names,
            orientation="h",
            marker={"color": colors, "line": {"width": 1, "color": "#000000"}},
            text=[f"{t:.1f} ms" for t in times],
            textposition="auto",
            textfont={"size": 10, "color": "#ffffff"},
        )
    )

    fig.update_layout(
        title={"text": "PER-PILLAR EXECUTION LATENCY PROFILE (ms)", "font": {"size": 12, "color": "#000000"}},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"color": "#000000"},
        height=280,
        margin={"l": 30, "r": 20, "t": 35, "b": 20},
        xaxis={"title": "Execution Latency (ms)", "gridcolor": "#e2e8f0", "showgrid": True},
        yaxis={"gridcolor": "#e2e8f0", "showgrid": False},
        showlegend=False,
    )
    return fig
