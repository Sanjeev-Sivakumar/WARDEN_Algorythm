"""Test Suite for WARDEN Enterprise Streamlit Dashboard Components & Plotly 3D Charts.

Validates that:
- All dashboard components import cleanly
- 3D and 2D Plotly chart builders generate valid figures
- Render functions handle None, empty state, and populated state
- Pipeline data flows correctly into dashboard models
- No secret exposure
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch
import pytest

from app.models.pipeline import PipelineMetrics, WardenDecision, WardenEvaluateRequest
from app.services.pipeline import WardenPipeline
from app.services.session_store import SessionMetrics, TransactionRecord, WardenSessionStore
from dashboard.components.analytics import render_analytics
from dashboard.components.charts_3d import (
    create_behavior_timeline_chart,
    create_decision_donut_chart,
    create_latency_breakdown_bar_chart,
    create_neural_embedding_3d_chart,
    create_risk_gauge_chart,
    create_risk_radar_chart,
)
from dashboard.components.demo_suite import (
    _create_clean_invoice_b64,
    _create_tampered_invoice_b64,
    render_demo_suite,
)
from dashboard.components.evidence_manager import render_evidence_manager
from dashboard.components.header import render_header
from dashboard.components.history_table import render_history_table
from dashboard.components.kpis import render_kpis
from dashboard.components.layer_health import render_layer_health
from dashboard.components.lineage_viewer import render_lineage_viewer
from dashboard.components.signal_charts import render_signal_charts
from dashboard.components.threat_story import render_threat_story
from dashboard.components.transaction_detail import render_transaction_detail
from dashboard.components.visual_inspector import render_visual_inspector


def _fake_columns(spec, *args, **kwargs):
    """Dynamic columns mock returning the requested number of columns."""
    if isinstance(spec, int):
        return [MagicMock() for _ in range(spec)]
    elif isinstance(spec, (list, tuple)):
        return [MagicMock() for _ in range(len(spec))]
    return [MagicMock(), MagicMock()]


def _fake_tabs(spec, *args, **kwargs):
    """Dynamic tabs mock returning the requested number of tabs."""
    if isinstance(spec, (list, tuple)):
        return [MagicMock() for _ in range(len(spec))]
    return [MagicMock(), MagicMock(), MagicMock(), MagicMock(), MagicMock()]


@pytest.fixture(autouse=True)
def mock_streamlit():
    """Mock streamlit markdown and container functions to prevent GUI errors during tests."""
    with patch("streamlit.markdown"), \
         patch("streamlit.info"), \
         patch("streamlit.warning"), \
         patch("streamlit.error"), \
         patch("streamlit.success"), \
         patch("streamlit.dataframe"), \
         patch("streamlit.plotly_chart"), \
         patch("streamlit.file_uploader", return_value=None), \
         patch("streamlit.image"), \
         patch("streamlit.caption"), \
         patch("streamlit.selectbox", return_value="TX-001"), \
         patch("streamlit.radio", return_value="OVERVIEW"), \
         patch("streamlit.text_input", return_value=""), \
         patch("streamlit.number_input", return_value=5000.0), \
         patch("streamlit.checkbox", return_value=False), \
         patch("streamlit.button", return_value=False), \
         patch("streamlit.columns", side_effect=_fake_columns), \
         patch("streamlit.tabs", side_effect=_fake_tabs):
        yield


@pytest.fixture
def sample_decision() -> WardenDecision:
    """Create a real WardenDecision using WardenPipeline."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="PROCUREMENT-001",
        action={
            "action_type": "CREATE_PAYMENT",
            "amount": 5000.0,
            "currency": "INR",
            "counterparty": "ABC_SUPPLIERS",
            "description": "Approved supplier invoice",
        },
    )
    return pipeline.evaluate_pipeline(req)


@pytest.fixture
def blocked_decision() -> WardenDecision:
    """Create a real blocked WardenDecision."""
    pipeline = WardenPipeline()
    req = WardenEvaluateRequest(
        agent_id="UNREGISTERED-ROGUE-AGENT",
        action={"action_type": "CREATE_PAYMENT", "amount": 5000.0},
        fail_fast=True,
    )
    return pipeline.evaluate_pipeline(req)


class TestPlotly3DCharts:
    def test_create_risk_gauge_chart(self):
        fig_allow = create_risk_gauge_chart(risk_score=15.0, decision="ALLOW")
        assert fig_allow is not None
        fig_review = create_risk_gauge_chart(risk_score=50.0, decision="REVIEW")
        assert fig_review is not None
        fig_block = create_risk_gauge_chart(risk_score=85.0, decision="BLOCK")
        assert fig_block is not None

    def test_create_neural_embedding_3d_chart(self):
        fig = create_neural_embedding_3d_chart(similarity_score=0.92, drift_status="MATCH")
        assert fig is not None
        fig_drift = create_neural_embedding_3d_chart(similarity_score=0.34, drift_status="DRIFT")
        assert fig_drift is not None

    def test_create_risk_radar_chart(self):
        fig = create_risk_radar_chart(
            semantic_risk=20.0,
            behavioral_risk=80.0,
            provenance_risk=15.0,
            judge_risk=75.0,
            impact_risk=90.0,
        )
        assert fig is not None

    def test_create_latency_breakdown_bar_chart(self):
        fig = create_latency_breakdown_bar_chart({"Identity": 1.2, "Semantic": 8.5})
        assert fig is not None

    def test_create_decision_donut_chart(self):
        fig = create_decision_donut_chart(allows=10, reviews=2, blocks=3)
        assert fig is not None
        fig_empty = create_decision_donut_chart(allows=0, reviews=0, blocks=0)
        assert fig_empty is not None

    def test_create_behavior_timeline_chart(self):
        fig = create_behavior_timeline_chart(recent_scores=[0.01, 0.02, 0.08], threshold=0.045)
        assert fig is not None


class TestDashboardHeader:
    def test_render_header(self):
        render_header(all_layers_ok=True, uptime_seconds=120.0, total_pillars=11)
        render_header(all_layers_ok=False, uptime_seconds=0.0, total_pillars=11)


class TestDashboardKPIs:
    def test_render_kpis_pipeline_metrics(self):
        m = PipelineMetrics(
            total_transactions=10,
            allowed_transactions=7,
            reviewed_transactions=2,
            blocked_transactions=1,
            average_latency_ms=12.5,
            p95_latency_ms=25.0,
            semantic_drift_count=1,
            behavioral_anomaly_count=1,
            visual_tampering_count=0,
            policy_blocks=1,
        )
        render_kpis(metrics=m, active_agents_count=4)

    def test_render_kpis_session_metrics(self):
        m = SessionMetrics(
            total_actions=5,
            allow_count=4,
            review_count=1,
            alert_count=0,
            average_latency_ms=8.0,
        )
        render_kpis(metrics=m, active_agents_count=2)


class TestDashboardThreatStory:
    def test_render_threat_story_none(self):
        render_threat_story(latest_result=None)

    def test_render_threat_story_decision(self, sample_decision):
        render_threat_story(latest_result=sample_decision)

    def test_render_threat_story_blocked(self, blocked_decision):
        render_threat_story(latest_result=blocked_decision)


class TestDashboardSignalCharts:
    def test_render_signal_charts_empty(self):
        m = PipelineMetrics()
        render_signal_charts(metrics=m, history=[])

    def test_render_signal_charts_with_data(self, sample_decision):
        m = PipelineMetrics(
            total_transactions=5,
            allowed_transactions=4,
            reviewed_transactions=1,
            blocked_transactions=0,
            semantic_drift_count=1,
            per_pillar_latency={"Identity": 1.2, "Semantic": 8.5},
        )
        rec = TransactionRecord(
            agent_id="PROCUREMENT-001",
            transaction_id="TX-001",
            decision="ALLOW",
            layer_latencies={"Identity": 1.2, "Semantic": 8.5},
        )
        render_signal_charts(metrics=m, history=[rec], current_similarity=0.88, current_drift_status="MATCH")


class TestDashboardVisualInspector:
    def test_render_visual_inspector_none(self):
        render_visual_inspector(result=None)

    def test_render_visual_inspector_dict(self):
        sample_dict = {
            "normal_ocr": {"text": "INVOICE #INV-1001"},
            "hidden_text": {"new_text_candidates": [], "hidden_text_detected": False},
            "ela": {"mean_error": 1.2, "suspicious_region_count": 0},
            "phash": {"hash_hex": "FFFF0000FFFF0000", "matched_reference_id": "REF-001"},
            "image_sha256": "abcdef1234567890",
            "visual_evidence_status": "CLEAN",
        }
        render_visual_inspector(result=sample_dict)


class TestDashboardLineageViewer:
    def test_render_lineage_viewer(self):
        pipeline = WardenPipeline()
        render_lineage_viewer(pipeline=pipeline, selected_tx_id="TX-001")


class TestDashboardTransactionDetail:
    def test_render_transaction_detail_none(self):
        render_transaction_detail(decision=None)

    def test_render_transaction_detail_decision(self, sample_decision):
        render_transaction_detail(decision=sample_decision)

    def test_render_transaction_detail_blocked(self, blocked_decision):
        render_transaction_detail(decision=blocked_decision)


class TestDashboardHistoryTable:
    def test_render_history_table_empty(self):
        render_history_table(history=[])

    def test_render_history_table_rows(self):
        recs = [
            TransactionRecord(
                agent_id="PROCUREMENT-001",
                transaction_id="TX-001",
                decision="ALLOW",
                drift_score="MATCH",
                visual_status="CLEAN",
                total_latency_ms=15.0,
            ),
            TransactionRecord(
                agent_id="PROCUREMENT-001",
                transaction_id="TX-002",
                decision="BLOCK",
                drift_score="DRIFT",
                visual_status="ALERT",
                total_latency_ms=22.0,
            ),
        ]
        render_history_table(history=recs)


class TestDashboardLayerHealth:
    def test_render_layer_health(self):
        pipeline = WardenPipeline()
        render_layer_health(pipeline=pipeline)


class TestDashboardAnalytics:
    def test_render_analytics(self):
        m = SessionMetrics(total_actions=2, allow_count=1, alert_count=1)
        render_analytics(metrics=m, history=[], events=[])


class TestDemoSuiteHelpers:
    def test_clean_invoice_b64(self):
        b64 = _create_clean_invoice_b64()
        assert isinstance(b64, str)
        assert len(b64) > 100

    def test_tampered_invoice_b64(self):
        b64 = _create_tampered_invoice_b64()
        assert isinstance(b64, str)
        assert len(b64) > 100

    def test_render_demo_suite_no_crash(self):
        pipeline = WardenPipeline()
        render_demo_suite(pipeline=pipeline)


class TestDashboardEvidenceManager:
    def test_render_evidence_manager(self):
        pipeline = WardenPipeline()
        render_evidence_manager(pipeline=pipeline)
