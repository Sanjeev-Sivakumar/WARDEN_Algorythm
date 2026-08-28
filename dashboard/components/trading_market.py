"""Security Risk Market (Trading-Terminal Inspired Candlestick & Volume Visualizer) for WARDEN Dashboard (White & Black Theme)."""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from app.services.session_store import TransactionRecord


def render_security_risk_market(
    history: List[TransactionRecord],
    time_window_minutes: int = 60,
    bucket_seconds: int = 30,
) -> None:
    """Render the Trading-Terminal Inspired Security Risk Market (Candlestick + Volume)."""
    st.markdown(
        """
        <div class="section-title">
            SECURITY RISK MARKET &amp; EVENT VOLUME (TRADING TERMINAL)
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not history:
        st.markdown(
            """
            <div class="trading-card" style="text-align: center; padding: 40px 20px;">
                <div style="font-size: 16px; font-weight: 900; color: #000000; letter-spacing: 0.5px;">
                    SECURITY RISK MARKET — STANDBY
                </div>
                <div style="color: #475569; font-size: 12px; max-width: 500px; margin: 8px auto 0 auto; font-weight: 600;">
                    No transaction telemetry in current window. Execute attack scenarios or submit an invoice document to observe real-time risk market candles, volume bars, and volatility.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Extract real transaction records with timestamps and risk scores
    records_data = []
    for h in history:
        meta = getattr(h, "metadata", {}) or {}
        risk_score = meta.get("risk_score")
        if risk_score is None:
            dec = h.decision.upper()
            risk_score = 6.8 if dec in ("ALLOW", "CLEAR") else (45.0 if dec == "REVIEW" else 85.0)

        # Parse timestamp
        ts = h.timestamp if hasattr(h, "timestamp") and isinstance(h.timestamp, datetime) else datetime.utcnow()
        dec = h.decision.upper()
        records_data.append({
            "timestamp": ts,
            "risk_score": float(risk_score),
            "decision": dec,
            "is_blocked": 1 if dec in ("BLOCK", "ALERT") else 0,
            "is_review": 1 if dec == "REVIEW" else 0,
            "is_allow": 1 if dec in ("ALLOW", "CLEAR") else 0,
        })

    df = pd.DataFrame(records_data)
    df = df.sort_values("timestamp").reset_index(drop=True)

    # If all timestamps are identical (e.g. fast demo clicks), space them sequentially for realistic market candles
    if len(df) > 1 and (df["timestamp"].max() - df["timestamp"].min()).total_seconds() < 5:
        base_time = datetime.utcnow() - timedelta(minutes=len(df))
        df["timestamp"] = [base_time + timedelta(minutes=i) for i in range(len(df))]

    # Group into time buckets or sequential clusters
    if len(df) >= 4:
        # Resample into buckets
        df = df.set_index("timestamp")
        
        # Adaptive resample freq
        time_span_sec = (df.index.max() - df.index.min()).total_seconds()
        if time_span_sec > 3600:
            freq = "5min"
        elif time_span_sec > 600:
            freq = "1min"
        else:
            freq = "30s"

        ohlc = df["risk_score"].resample(freq).ohlc().dropna()
        vol = df["risk_score"].resample(freq).count()
        blocked_vol = df["is_blocked"].resample(freq).sum()
        review_vol = df["is_review"].resample(freq).sum()
        allow_vol = df["is_allow"].resample(freq).sum()

        candles_df = pd.DataFrame({
            "open": ohlc["open"],
            "high": ohlc["high"],
            "low": ohlc["low"],
            "close": ohlc["close"],
            "volume": vol,
            "blocked": blocked_vol,
            "review": review_vol,
            "allow": allow_vol,
        }).dropna()
    else:
        # Create discrete sequential candles for small numbers of transactions
        candles_data = []
        for idx, row in df.iterrows():
            r = row["risk_score"]
            candles_data.append({
                "timestamp": row["timestamp"],
                "open": max(0.0, r - 1.5),
                "high": min(100.0, r + 2.0),
                "low": max(0.0, r - 3.0),
                "close": r,
                "volume": 1,
                "blocked": row["is_blocked"],
                "review": row["is_review"],
                "allow": row["is_allow"],
            })
        candles_df = pd.DataFrame(candles_data).set_index("timestamp")

    if candles_df.empty:
        st.info("Insufficient risk data to render market candles.")
        return

    # Construct Plotly Dual-Row (Candlestick + Volume Subplot)
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=("SECURITY RISK OSCILLATION (0 - 100 RISK INDEX)", "TRANSACTION & INCIDENT VOLUME"),
        row_heights=[0.68, 0.32],
    )

    # Custom Hover Template
    hover_texts = []
    for idx_ts, row in candles_df.iterrows():
        ts_str = idx_ts.strftime("%H:%M:%S") if isinstance(idx_ts, datetime) else str(idx_ts)
        txt = (
            f"<b>TIME: {ts_str}</b><br>"
            f"━━━━━━━━━━━━━━━━━━━━━━<br>"
            f"Transactions: {int(row['volume'])}<br>"
            f"OPEN:  {row['open']:.1f} pts<br>"
            f"HIGH:  {row['high']:.1f} pts<br>"
            f"LOW:   {row['low']:.1f} pts<br>"
            f"CLOSE: {row['close']:.1f} pts<br>"
            f"──────────────────────<br>"
            f"BLOCKED: {int(row['blocked'])} | REVIEW: {int(row['review'])} | ALLOW: {int(row['allow'])}"
        )
        hover_texts.append(txt)

    # 1. Candlestick Trace
    fig.add_trace(
        go.Candlestick(
            x=candles_df.index,
            open=candles_df["open"],
            high=candles_df["high"],
            low=candles_df["low"],
            close=candles_df["close"],
            name="Risk Market",
            increasing_line_color="#dc2626",
            increasing_fillcolor="rgba(220, 38, 38, 0.5)",
            decreasing_line_color="#16a34a",
            decreasing_fillcolor="rgba(22, 163, 74, 0.5)",
            hoverinfo="text",
            hovertext=hover_texts,
        ),
        row=1,
        col=1,
    )

    # Add Safe/Review/Critical Threshold Horizontal Bands
    fig.add_hrect(
        y0=0, y1=30,
        fillcolor="rgba(22, 163, 74, 0.08)",
        layer="below", line_width=0,
        row=1, col=1,
    )
    fig.add_hrect(
        y0=30, y1=70,
        fillcolor="rgba(202, 138, 4, 0.08)",
        layer="below", line_width=0,
        row=1, col=1,
    )
    fig.add_hrect(
        y0=70, y1=100,
        fillcolor="rgba(220, 38, 38, 0.10)",
        layer="below", line_width=0,
        row=1, col=1,
    )

    # Threshold Reference Lines
    fig.add_hline(y=30, line_dash="dash", line_color="#ca8a04", line_width=1.5, row=1, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="#dc2626", line_width=1.5, row=1, col=1)

    # 2. Volume Bars Trace
    bar_colors = [
        "#dc2626" if b > 0 else ("#ca8a04" if rev > 0 else "#0284c7")
        for b, rev in zip(candles_df["blocked"], candles_df["review"])
    ]

    fig.add_trace(
        go.Bar(
            x=candles_df.index,
            y=candles_df["volume"],
            name="Event Volume",
            marker_color=bar_colors,
            marker_line={"color": "#000000", "width": 1},
            opacity=0.9,
            hoverinfo="text",
            hovertext=[f"Volume: {int(v)} events (Blocked: {int(b)})" for v, b in zip(candles_df["volume"], candles_df["blocked"])],
        ),
        row=2,
        col=1,
    )

    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#000000", "size": 11},
        height=450,
        margin={"l": 40, "r": 20, "t": 40, "b": 20},
        xaxis={"rangeslider": {"visible": False}, "gridcolor": "#e2e8f0", "showgrid": True},
        yaxis={"title": "Risk Index", "range": [0, 105], "gridcolor": "#e2e8f0", "showgrid": True},
        xaxis2={"gridcolor": "#e2e8f0", "showgrid": True},
        yaxis2={"title": "Volume", "gridcolor": "#e2e8f0", "showgrid": True},
        showlegend=False,
    )

    st.plotly_chart(fig, use_container_width=True)
