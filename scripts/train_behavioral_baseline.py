"""Script to train and persist behavioral autoencoder baselines for agents."""

import os
from pathlib import Path
import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.behavior.dataset import generate_synthetic_normal_windows
from app.services.behavior.trainer import BehavioralTrainer


def train_all_baselines(output_dir: Path = Path("models/behavioral")) -> None:
    """Train behavioral autoencoders for baseline agents."""
    output_dir.mkdir(parents=True, exist_ok=True)
    trainer = BehavioralTrainer()

    agents = [
        ("PROCUREMENT-001", 300, 10),
        ("FINANCE-001", 300, 10),
        ("DEFAULT", 200, 10),
    ]

    print("=" * 70)
    print("WARDEN — Training Behavioral Monitoring Autoencoders (Pillar 6)")
    print("=" * 70)

    for agent_id, num_windows, window_size in agents:
        print(f"\n[+] Generating {num_windows} synthetic normal windows for '{agent_id}'...")
        normal_data = generate_synthetic_normal_windows(
            agent_id=agent_id, num_windows=num_windows, window_size=window_size
        )

        print(f"[*] Training PyTorch Autoencoder (input_dim=24, latent_dim=8)...")
        model, scaler, meta = trainer.train(
            agent_id=agent_id,
            normal_windows=normal_data,
            epochs=50,
            batch_size=32,
            lr=0.003,
            threshold_percentile=95.0,
            output_dir=output_dir,
            baseline_version=1,
        )

        print(f"    ✓ Baseline version:        v{meta.baseline_version}")
        print(f"    ✓ Normal mean error (MSE): {meta.normal_mean_error:.4f}")
        print(f"    ✓ Normal std dev (MSE):    {meta.normal_std_error:.4f}")
        print(f"    ✓ Calibrated 95th %ile:    {meta.threshold_value:.4f}")
        print(f"    ✓ Artifacts saved to:      {output_dir / agent_id}")

    print("\n" + "=" * 70)
    print("All behavioral baselines successfully trained and calibrated.")
    print("=" * 70)


if __name__ == "__main__":
    train_all_baselines()
