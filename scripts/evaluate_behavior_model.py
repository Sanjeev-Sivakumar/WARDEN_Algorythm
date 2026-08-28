import os
from pathlib import Path
import sys
import numpy as np

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.behavior import AnalyzeBehaviorRequest
from app.services.behavior.behavior_service import BehavioralMonitoringService
from app.services.behavior.dataset import (
    generate_synthetic_anomalies,
    generate_synthetic_normal_windows,
)


def evaluate_model(agent_id: str = "PROCUREMENT-001") -> None:
    """Evaluate Autoencoder reconstruction errors and classification performance."""
    service = BehavioralMonitoringService()
    meta = service.get_baseline_metadata(agent_id)

    print("=" * 80)
    print(f"📊 WARDEN PILLAR 6 — BEHAVIORAL AUTOENCODER EVALUATION ({agent_id})")
    print("=" * 80)
    print(f"Baseline Version:     v{meta.baseline_version}")
    print(f"Feature Dimension:    {meta.input_dim} features")
    print(f"Latent Bottleneck:    {meta.latent_dim} dimensions")
    print(f"Calibrated Threshold: {meta.threshold_value:.4f} (at {meta.threshold_percentile}th percentile)")
    print("=" * 80)

    # 1. Evaluate Normal Test Data (100 held-out normal windows)
    normal_test = generate_synthetic_normal_windows(
        agent_id=agent_id, num_windows=100, window_size=10, seed=999
    )
    normal_scores = []
    normal_preds = []

    for idx, win in enumerate(normal_test):
        req = AnalyzeBehaviorRequest(
            transaction_id=f"TX-TEST-NORM-{idx}",
            agent_id=agent_id,
            recent_actions=win,
        )
        res, _ = service.analyze_behavior(req)
        normal_scores.append(res.anomaly_score)
        normal_preds.append(1 if res.behavior_status.value == "ANOMALOUS" else 0)

    # 2. Evaluate Synthetic Anomalies (100 anomaly windows across 5 classes)
    anomaly_test = generate_synthetic_anomalies(
        agent_id=agent_id, num_windows=100, window_size=10, seed=777
    )
    anomaly_scores_by_class = {}
    anomaly_preds = []

    for idx, (aclass, win) in enumerate(anomaly_test):
        req = AnalyzeBehaviorRequest(
            transaction_id=f"TX-TEST-ANOM-{idx}",
            agent_id=agent_id,
            recent_actions=win,
        )
        res, _ = service.analyze_behavior(req)
        anomaly_scores_by_class.setdefault(aclass, []).append(res.anomaly_score)
        anomaly_preds.append(1 if res.behavior_status.value == "ANOMALOUS" else 0)

    # 3. Statistical Distributions
    norm_arr = np.array(normal_scores)
    print("\n[NORMAL RECONSTRUCTION ERROR DISTRIBUTION]")
    print(f"  Sample Count:       {len(norm_arr)}")
    print(f"  Mean MSE Error:     {np.mean(norm_arr):.4f}")
    print(f"  Median MSE Error:   {np.median(norm_arr):.4f}")
    print(f"  Std Dev:            {np.std(norm_arr):.4f}")
    print(f"  Min Error:          {np.min(norm_arr):.4f}")
    print(f"  Max Error:          {np.max(norm_arr):.4f}")

    print("\n[ANOMALY RECONSTRUCTION ERROR BY ATTACK CLASS]")
    for aclass, scores in anomaly_scores_by_class.items():
        arr = np.array(scores)
        print(f"  • {aclass:<24}: Mean MSE = {np.mean(arr):.4f}, Median = {np.median(arr):.4f}, Min = {np.min(arr):.4f}")

    # 4. Classification Metrics
    # Ground truth: normal = 0, anomaly = 1
    y_true = np.array([0] * len(normal_preds) + [1] * len(anomaly_preds))
    y_pred = np.array(normal_preds + anomaly_preds)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / len(y_true)

    print("\n[CLASSIFICATION PERFORMANCE MATRIX]")
    print(f"  True Positives (TP):  {tp:<4} (Anomalies correctly flagged)")
    print(f"  False Positives (FP): {fp:<4} (Normal flagged as anomalous)")
    print(f"  True Negatives (TN):  {tn:<4} (Normal correctly allowed)")
    print(f"  False Negatives (FN): {fn:<4} (Anomalies missed)")
    print("  " + "─" * 40)
    print(f"  Precision:            {precision * 100:.2f}%")
    print(f"  Recall:               {recall * 100:.2f}%")
    print(f"  F1 Score:             {f1:.4f}")
    print(f"  Accuracy:             {accuracy * 100:.2f}%")

    print("\n" + "=" * 80)
    print("NOTE: Proof-of-concept evaluation on synthetic behavioral data.")
    print("=" * 80)


if __name__ == "__main__":
    evaluate_model()
