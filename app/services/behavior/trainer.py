"""Trainer for fitting Behavioral Autoencoders on agent baseline data."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from app.models.behavior import (
    BehavioralActionItem,
    BehavioralBaselineMetadata,
)
from app.services.behavior.feature_extractor import BehavioralFeatureExtractor
from app.services.behavior.model import BehavioralAutoencoder
from app.services.behavior.scaler import BehavioralStandardScaler

logger = logging.getLogger("warden.behavior.trainer")


class BehavioralTrainer:
    """Trains behavioral autoencoders and calibrates anomaly thresholds."""

    def __init__(self, device: Optional[str] = None) -> None:
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.extractor = BehavioralFeatureExtractor()

    def train(
        self,
        agent_id: str,
        normal_windows: List[List[BehavioralActionItem]],
        val_ratio: float = 0.2,
        epochs: int = 60,
        batch_size: int = 32,
        lr: float = 0.003,
        latent_dim: int = 8,
        threshold_percentile: float = 95.0,
        output_dir: Optional[Path] = None,
        baseline_version: int = 1,
    ) -> Tuple[BehavioralAutoencoder, BehavioralStandardScaler, BehavioralBaselineMetadata]:
        """Train autoencoder, calibrate threshold, and persist model artifacts."""
        if len(normal_windows) < 10:
            raise ValueError("Training requires at least 10 normal behavioral windows.")

        # 1. Extract feature matrix
        feature_list = []
        for actions in normal_windows:
            vec, _ = self.extractor.extract(actions)
            feature_list.append(vec)

        X = np.stack(feature_list, axis=0)  # Shape (N, 24)
        n_samples, input_dim = X.shape

        # 2. Train / Val Split
        n_val = max(int(n_samples * val_ratio), 5)
        n_train = n_samples - n_val

        indices = np.random.permutation(n_samples)
        train_idx, val_idx = indices[:n_train], indices[n_train:]

        X_train_raw = X[train_idx]
        X_val_raw = X[val_idx]

        # 3. Fit scaler strictly on training normal data
        scaler = BehavioralStandardScaler()
        scaler.fit(X_train_raw, feature_names=self.extractor.feature_names)

        X_train = scaler.transform(X_train_raw)
        X_val = scaler.transform(X_val_raw)

        # 4. Prepare PyTorch datasets
        train_dataset = TensorDataset(torch.from_numpy(X_train).float())
        train_loader = DataLoader(
            train_dataset, batch_size=batch_size, shuffle=True, drop_last=(len(train_dataset) > batch_size)
        )

        # 5. Initialize Model
        model = BehavioralAutoencoder(
            input_dim=input_dim,
            hidden_dim1=32,
            hidden_dim2=16,
            latent_dim=latent_dim,
        ).to(self.device)

        criterion = nn.MSELoss()
        optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode="min", factor=0.5, patience=8
        )

        # 6. Training Loop
        model.train()
        for epoch in range(epochs):
            total_loss = 0.0
            for (batch_x,) in train_loader:
                batch_x = batch_x.to(self.device)
                optimizer.zero_grad()
                recon_x = model(batch_x)
                loss = criterion(recon_x, batch_x)
                loss.backward()
                optimizer.step()
                total_loss += loss.item() * len(batch_x)

            epoch_loss = total_loss / n_train
            scheduler.step(epoch_loss)

        # 7. Evaluate on held-out Validation Normal Data
        model.eval()
        with torch.no_grad():
            val_tensor = torch.from_numpy(X_val).float().to(self.device)
            val_recon = model(val_tensor)
            val_errors = (val_tensor - val_recon).pow(2).mean(dim=-1).cpu().numpy()

        normal_mean = float(np.mean(val_errors))
        normal_std = float(np.std(val_errors))
        threshold_val = float(np.percentile(val_errors, threshold_percentile))

        # Ensure threshold is meaningfully above mean normal error
        threshold_val = max(threshold_val, normal_mean + 1.5 * normal_std)

        now_str = datetime.now(timezone.utc).isoformat()
        metadata = BehavioralBaselineMetadata(
            agent_id=agent_id,
            baseline_version=baseline_version,
            model_name="WARDEN-Behavioral-Autoencoder",
            model_version="v1.0.0",
            training_timestamp=now_str,
            feature_names=self.extractor.feature_names,
            input_dim=input_dim,
            latent_dim=latent_dim,
            threshold_percentile=threshold_percentile,
            threshold_value=round(threshold_val, 4),
            normal_mean_error=round(normal_mean, 4),
            normal_std_error=round(normal_std, 4),
            training_sample_count=n_train,
            device=str(self.device),
        )

        # 8. Persist Artifacts if output_dir specified
        if output_dir is not None:
            save_path = Path(output_dir) / agent_id
            save_path.mkdir(parents=True, exist_ok=True)

            # Model weights
            torch.save(model.state_dict(), save_path / "autoencoder.pt")
            # Scaler
            scaler.save(save_path / "scaler.json")
            # Metadata
            with open(save_path / "metadata.json", "w", encoding="utf-8") as f:
                json.dump(metadata.model_dump(), f, indent=2)

            logger.info(
                f"Saved behavioral baseline for {agent_id} to {save_path} (Threshold: {threshold_val:.4f})"
            )

        return model, scaler, metadata
