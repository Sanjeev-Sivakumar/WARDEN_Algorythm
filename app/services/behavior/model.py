"""PyTorch Autoencoder model for unsupervised behavioral anomaly detection."""

from typing import Tuple, Union
import numpy as np
import torch
import torch.nn as nn


class BehavioralAutoencoder(nn.Module):
    """Deep neural autoencoder for agent behavioral sequence reconstruction."""

    def __init__(
        self,
        input_dim: int = 24,
        hidden_dim1: int = 32,
        hidden_dim2: int = 16,
        latent_dim: int = 8,
    ) -> None:
        super().__init__()
        self.input_dim = input_dim
        self.latent_dim = latent_dim

        # Encoder: input_dim -> hidden1 -> hidden2 -> latent
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim1),
            nn.BatchNorm1d(hidden_dim1),
            nn.LeakyReLU(negative_slope=0.1),
            nn.Linear(hidden_dim1, hidden_dim2),
            nn.BatchNorm1d(hidden_dim2),
            nn.LeakyReLU(negative_slope=0.1),
            nn.Linear(hidden_dim2, latent_dim),
        )

        # Decoder: latent -> hidden2 -> hidden1 -> input_dim
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim2),
            nn.BatchNorm1d(hidden_dim2),
            nn.LeakyReLU(negative_slope=0.1),
            nn.Linear(hidden_dim2, hidden_dim1),
            nn.BatchNorm1d(hidden_dim1),
            nn.LeakyReLU(negative_slope=0.1),
            nn.Linear(hidden_dim1, input_dim),
        )

    def encode(self, x: torch.Tensor) -> torch.Tensor:
        """Map feature vector into low-dimensional latent space."""
        return self.encoder(x)

    def decode(self, z: torch.Tensor) -> torch.Tensor:
        """Reconstruct feature vector from latent representation."""
        return self.decoder(z)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward pass through encoder and decoder."""
        z = self.encode(x)
        return self.decode(z)

    def compute_reconstruction_error(
        self, x: Union[np.ndarray, torch.Tensor]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute MSE reconstruction error and reconstructed vectors.
        
        Returns:
            Tuple of (mse_errors, x_recon)
        """
        self.eval()
        with torch.no_grad():
            if isinstance(x, np.ndarray):
                is_single = x.ndim == 1
                x_tensor = torch.from_numpy(x).float()
                if is_single:
                    x_tensor = x_tensor.unsqueeze(0)
            else:
                is_single = x.ndim == 1
                x_tensor = x if not is_single else x.unsqueeze(0)

            # Move to same device
            device = next(self.parameters()).device
            x_tensor = x_tensor.to(device)

            x_recon = self.forward(x_tensor)
            diff = (x_tensor - x_recon).pow(2)
            mse = diff.mean(dim=-1).cpu().numpy()
            recon_arr = x_recon.cpu().numpy()

            if is_single and isinstance(x, np.ndarray) and x.ndim == 1:
                return float(mse[0]), recon_arr[0]
            return mse, recon_arr
