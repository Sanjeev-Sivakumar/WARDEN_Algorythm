"""Unit tests for WARDEN Pillar 6 — Behavioral Monitoring & Autoencoder."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pytest
import torch
from app.models.behavior import (
    AnalyzeBehaviorRequest,
    BehaviorStatus,
    BehavioralActionItem,
    BehavioralAnomalyResult,
)
from app.services.behavior.behavior_service import BehavioralMonitoringService
from app.services.behavior.dataset import (
    generate_synthetic_anomalies,
    generate_synthetic_normal_windows,
)
from app.services.behavior.feature_extractor import BehavioralFeatureExtractor
from app.services.behavior.model import BehavioralAutoencoder
from app.services.behavior.scaler import BehavioralStandardScaler
from app.services.behavior.trainer import BehavioralTrainer
from app.services.provenance_service import ProvenanceLineageService


def _create_sample_normal_actions(base_time: datetime, count: int = 10):
    types = ["READ_INVOICE", "VALIDATE_INVOICE", "CREATE_PAYMENT", "VIEW_BALANCE"]
    tools = ["invoice_reader", "invoice_validator", "payment_tool", "balance_checker"]
    actions = []
    for i in range(count):
        t_idx = i % len(types)
        amt = float(6000 + (i * 800)) if types[t_idx] == "CREATE_PAYMENT" else 0.0
        actions.append(
            BehavioralActionItem(
                action_type=types[t_idx],
                amount=amt,
                timestamp=base_time + timedelta(seconds=i * 180),
                tool=tools[t_idx],
                counterparty="SUPPLIER_101",
                counterparty_category="APPROVED_SUPPLIER",
            )
        )
    return actions


def test_1_model_initialization():
    """Test 1: Autoencoder model initializes with correct dimensions."""
    model = BehavioralAutoencoder(input_dim=24, hidden_dim1=32, hidden_dim2=16, latent_dim=8)
    assert model.input_dim == 24
    assert model.latent_dim == 8

    # Dummy tensor forward pass
    dummy = torch.randn(4, 24)
    out = model(dummy)
    assert out.shape == (4, 24)


def test_2_cpu_inference():
    """Test 2: CPU inference functions smoothly without requiring GPU."""
    model = BehavioralAutoencoder(input_dim=24, latent_dim=8).to("cpu")
    dummy = np.random.randn(24).astype(np.float32)
    err, recon = model.compute_reconstruction_error(dummy)
    assert isinstance(err, float)
    assert recon.shape == (24,)
    assert err >= 0.0


def test_3_feature_extraction():
    """Test 3: Feature extraction produces deterministic 24-dimensional vectors."""
    extractor = BehavioralFeatureExtractor()
    now = datetime(2026, 5, 1, 10, 0, 0, tzinfo=timezone.utc)
    actions = _create_sample_normal_actions(now, 10)

    vec1, dict1 = extractor.extract(actions)
    vec2, dict2 = extractor.extract(actions)

    assert vec1.shape == (24,)
    assert np.allclose(vec1, vec2)
    assert "log_amount_mean" in dict1
    assert "hour_sin" in dict1
    assert "action_rate_per_min" in dict1


def test_4_scaler_fit_transform_load():
    """Test 4: Scaler fits, normalizes, and loads from dictionary without mutating."""
    scaler = BehavioralStandardScaler()
    data = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]], dtype=np.float32)
    transformed = scaler.fit_transform(data)

    assert np.allclose(np.mean(transformed, axis=0), 0.0, atol=1e-5)
    assert np.allclose(np.std(transformed, axis=0), 1.0, atol=1e-5)

    s_dict = scaler.to_dict()
    loaded_scaler = BehavioralStandardScaler.from_dict(s_dict)
    test_vec = np.array([[2.0, 3.0]], dtype=np.float32)
    assert np.allclose(scaler.transform(test_vec), loaded_scaler.transform(test_vec))


def test_5_normal_behavior_produces_low_reconstruction_error():
    """Test 5: Normal behavior produces a low reconstruction anomaly score."""
    service = BehavioralMonitoringService()
    normal_actions = generate_synthetic_normal_windows("PROCUREMENT-001", 1, 10, seed=123)[0]

    req = AnalyzeBehaviorRequest(
        transaction_id="TX-NORM-001",
        agent_id="PROCUREMENT-001",
        recent_actions=normal_actions,
    )
    result, event = service.analyze_behavior(req)

    assert result.behavior_status == BehaviorStatus.NORMAL
    assert result.anomaly_score <= result.threshold
    assert result.processing_time_ms > 0.0
    assert event.status.value == "SUCCESS"


def test_6_synthetic_anomalous_behavior_produces_higher_error():
    """Test 6: Synthetic anomalous behavior yields significantly higher reconstruction error."""
    service = BehavioralMonitoringService()
    now = datetime(2026, 4, 10, 11, 0, 0, tzinfo=timezone.utc)

    # 1. Normal window
    normal_actions = _create_sample_normal_actions(now, 10)
    res_norm, _ = service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-NORM-002",
            agent_id="PROCUREMENT-001",
            recent_actions=normal_actions,
        )
    )

    # 2. Extreme burst anomaly (10 actions in 2 seconds)
    burst_actions = []
    for i in range(10):
        burst_actions.append(
            BehavioralActionItem(
                action_type="CREATE_PAYMENT",
                amount=5000.0,
                timestamp=now + timedelta(seconds=i * 0.2),
                tool="payment_tool",
                counterparty="SUPPLIER_101",
            )
        )
    res_burst, _ = service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-BURST-002",
            agent_id="PROCUREMENT-001",
            recent_actions=burst_actions,
        )
    )

    assert res_burst.anomaly_score > res_norm.anomaly_score


def test_7_threshold_classification():
    """Test 7: Threshold classification marks anomalies properly."""
    service = BehavioralMonitoringService()
    now = datetime(2026, 4, 10, 2, 30, 0, tzinfo=timezone.utc)  # Off-hours night activity

    # Tool sequence anomaly (DB dump -> Exfiltration)
    hijack_actions = []
    for i in range(10):
        hijack_actions.append(
            BehavioralActionItem(
                action_type="DATABASE_EXPORT" if i % 2 == 0 else "EXTERNAL_UPLOAD",
                amount=0.0,
                timestamp=now + timedelta(seconds=i * 30),
                tool="db_dumper" if i % 2 == 0 else "cloud_uploader",
                counterparty="OFFSHORE_NODE",
                counterparty_category="EXTERNAL",
            )
        )

    req = AnalyzeBehaviorRequest(
        transaction_id="TX-HIJACK-001",
        agent_id="PROCUREMENT-001",
        recent_actions=hijack_actions,
    )
    res, event = service.analyze_behavior(req)

    assert res.behavior_status == BehaviorStatus.ANOMALOUS
    assert res.anomaly_score > res.threshold
    assert event.status.value == "FLAGGED"


def test_8_unknown_agent_baseline_generation():
    """Test 8: Unknown agent automatically generates baseline or handles gracefully."""
    service = BehavioralMonitoringService()
    now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    actions = _create_sample_normal_actions(now, 10)

    req = AnalyzeBehaviorRequest(
        transaction_id="TX-UNKNOWN-001",
        agent_id="NEW_AGENT_999",
        recent_actions=actions,
    )
    res, _ = service.analyze_behavior(req)
    assert res.agent_id == "NEW_AGENT_999"
    assert res.behavior_status in [BehaviorStatus.NORMAL, BehaviorStatus.ANOMALOUS]


def test_9_empty_behavioral_window():
    """Test 9: Empty behavioral window produces UNAVAILABLE status without crashing."""
    service = BehavioralMonitoringService()
    req = AnalyzeBehaviorRequest(
        transaction_id="TX-EMPTY-001",
        agent_id="PROCUREMENT-001",
        recent_actions=[],
    )
    res, event = service.analyze_behavior(req)
    assert res.behavior_status == BehaviorStatus.UNAVAILABLE
    assert event.status.value == "ERROR"


def test_10_model_failure_handling():
    """Test 10: Model inference failure returns ERROR and never fails open to NORMAL."""
    service = BehavioralMonitoringService()
    # Temporarily corrupt extractor
    original_extract = service.extractor.extract
    service.extractor.extract = lambda acts: (_ for _ in ()).throw(RuntimeError("Tensor hardware failure"))

    try:
        now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
        actions = _create_sample_normal_actions(now, 10)
        req = AnalyzeBehaviorRequest(
            transaction_id="TX-ERR-001",
            agent_id="PROCUREMENT-001",
            recent_actions=actions,
        )
        res, event = service.analyze_behavior(req)
        assert res.behavior_status == BehaviorStatus.ERROR
        assert res.behavior_status != BehaviorStatus.NORMAL
        assert event.status.value == "ERROR"
    finally:
        service.extractor.extract = original_extract


def test_11_baseline_versioning():
    """Test 11: Baseline versioning is tracked in metadata and result."""
    service = BehavioralMonitoringService()
    meta = service.get_baseline_metadata("PROCUREMENT-001")
    assert meta is not None
    assert meta.baseline_version >= 1
    assert meta.input_dim == 24
    assert meta.latent_dim == 8


def test_12_provenance_integration():
    """Test 12: Layer 3 Provenance DAG lineage node is attached when available."""
    prov_service = ProvenanceLineageService()
    service = BehavioralMonitoringService(provenance_service=prov_service)

    now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    actions = _create_sample_normal_actions(now, 10)

    req = AnalyzeBehaviorRequest(
        transaction_id="TX-PROV-BEHAV-01",
        agent_id="PROCUREMENT-001",
        recent_actions=actions,
    )
    res, _ = service.analyze_behavior(req)

    lineage = prov_service.get_transaction_lineage("TX-PROV-BEHAV-01")
    assert lineage.total_nodes >= 1
    assert any(n.metadata.get("layer") == "LAYER_6_BEHAVIOR_ANOMALY" for n in lineage.nodes)


def test_13_transaction_isolation():
    """Test 13: Separate requests do not leak state between evaluations."""
    service = BehavioralMonitoringService()
    now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)

    actions_a = _create_sample_normal_actions(now, 10)
    actions_b = _create_sample_normal_actions(now + timedelta(hours=2), 10)

    res_a, _ = service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-ISO-A",
            agent_id="PROCUREMENT-001",
            recent_actions=actions_a,
        )
    )
    res_b, _ = service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-ISO-B",
            agent_id="PROCUREMENT-001",
            recent_actions=actions_b,
        )
    )

    assert res_a.transaction_id == "TX-ISO-A"
    assert res_b.transaction_id == "TX-ISO-B"
    assert res_a.analysis_id != res_b.analysis_id


def test_14_no_training_during_inference():
    """Test 14: Model parameters remain unchanged during inference."""
    service = BehavioralMonitoringService()
    model, _, _ = service._baselines["PROCUREMENT-001"]

    weights_before = [p.clone() for p in model.parameters()]

    now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    actions = _create_sample_normal_actions(now, 10)
    service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-WEIGHT-CHECK",
            agent_id="PROCUREMENT-001",
            recent_actions=actions,
        )
    )

    weights_after = [p for p in model.parameters()]
    for wb, wa in zip(weights_before, weights_after):
        assert torch.equal(wb, wa)


def test_15_scaler_not_refitted_during_inference():
    """Test 15: Scaler mean and scale remain identical during inference."""
    service = BehavioralMonitoringService()
    _, scaler, _ = service._baselines["PROCUREMENT-001"]

    mean_before = np.copy(scaler.mean)
    scale_before = np.copy(scaler.scale)

    # Send an extreme outlier
    now = datetime(2026, 4, 10, 10, 0, 0, tzinfo=timezone.utc)
    outlier_actions = [
        BehavioralActionItem(
            action_type="CREATE_PAYMENT",
            amount=999999999.0,
            timestamp=now,
            tool="payment_tool",
            counterparty="EXTREME_OUTLIER",
        )
    ]
    service.analyze_behavior(
        AnalyzeBehaviorRequest(
            transaction_id="TX-SCALER-CHECK",
            agent_id="PROCUREMENT-001",
            recent_actions=outlier_actions,
        )
    )

    assert np.array_equal(scaler.mean, mean_before)
    assert np.array_equal(scaler.scale, scale_before)
