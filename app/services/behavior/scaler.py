"""StandardScaler for behavioral feature normalization."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import numpy as np


class BehavioralStandardScaler:
    """Z-score standard scaler fitted strictly on normal training data."""

    def __init__(
        self,
        mean: Optional[np.ndarray] = None,
        scale: Optional[np.ndarray] = None,
        feature_names: Optional[List[str]] = None,
        eps: float = 1e-7,
    ) -> None:
        self.mean = mean
        self.scale = scale
        self.feature_names = feature_names or []
        self.eps = eps
        self.is_fitted = mean is not None and scale is not None

    def fit(self, X: np.ndarray, feature_names: Optional[List[str]] = None) -> "BehavioralStandardScaler":
        """Fit scaler on training normal feature matrix X."""
        X_arr = np.asarray(X, dtype=np.float64)
        if X_arr.ndim == 1:
            X_arr = X_arr.reshape(1, -1)

        self.mean = np.mean(X_arr, axis=0)
        self.scale = np.std(X_arr, axis=0)
        # Avoid division by zero
        self.scale = np.where(self.scale < self.eps, 1.0, self.scale)
        if feature_names:
            self.feature_names = list(feature_names)
        self.is_fitted = True
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        """Standardize feature matrix or vector X using pre-fitted parameters."""
        if not self.is_fitted or self.mean is None or self.scale is None:
            raise RuntimeError("BehavioralStandardScaler is not fitted yet.")

        X_arr = np.asarray(X, dtype=np.float32)
        return (X_arr - self.mean.astype(np.float32)) / self.scale.astype(np.float32)

    def fit_transform(self, X: np.ndarray, feature_names: Optional[List[str]] = None) -> np.ndarray:
        """Fit and transform feature matrix."""
        return self.fit(X, feature_names).transform(X)

    def inverse_transform(self, X: np.ndarray) -> np.ndarray:
        """Reverse standardization."""
        if not self.is_fitted or self.mean is None or self.scale is None:
            raise RuntimeError("BehavioralStandardScaler is not fitted yet.")

        X_arr = np.asarray(X, dtype=np.float32)
        return (X_arr * self.scale.astype(np.float32)) + self.mean.astype(np.float32)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize scaler parameters to JSON-serializable dictionary."""
        if not self.is_fitted:
            raise RuntimeError("Cannot serialize unfitted scaler.")
        return {
            "mean": self.mean.tolist() if self.mean is not None else [],
            "scale": self.scale.tolist() if self.scale is not None else [],
            "feature_names": self.feature_names,
            "eps": self.eps,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BehavioralStandardScaler":
        """Reconstruct scaler from dictionary."""
        mean = np.array(data["mean"], dtype=np.float64) if data.get("mean") else None
        scale = np.array(data["scale"], dtype=np.float64) if data.get("scale") else None
        return cls(
            mean=mean,
            scale=scale,
            feature_names=data.get("feature_names", []),
            eps=data.get("eps", 1e-7),
        )

    def save(self, filepath: Union[str, Path]) -> None:
        """Save scaler to JSON file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, filepath: Union[str, Path]) -> "BehavioralStandardScaler":
        """Load scaler from JSON file."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
