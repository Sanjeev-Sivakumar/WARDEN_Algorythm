"""Behavioral Monitoring Service orchestrating feature extraction, autoencoder inference, and DAG provenance."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
import torch
from app.models.behavior import (
    AnalyzeBehaviorRequest,
    BehaviorStatus,
    BehavioralActionItem,
    BehavioralAnomalyResult,
    BehavioralBaselineMetadata,
)
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import LineageNode, NodeType
from app.services.behavior.dataset import generate_synthetic_normal_windows
from app.services.behavior.feature_extractor import BehavioralFeatureExtractor
from app.services.behavior.model import BehavioralAutoencoder
from app.services.behavior.scaler import BehavioralStandardScaler
from app.services.behavior.trainer import BehavioralTrainer
from app.services.provenance_service import ProvenanceLineageService

logger = logging.getLogger("warden.behavior.service")

DEFAULT_MODEL_DIR = Path("models/behavioral")


class BehavioralMonitoringService:
    """Enterprise behavioral monitoring service utilizing neural autoencoders for temporal anomaly detection."""

    def __init__(
        self,
        model_dir: Union[str, Path] = DEFAULT_MODEL_DIR,
        provenance_service: Optional[ProvenanceLineageService] = None,
        device: Optional[str] = None,
        auto_seed_baselines: bool = True,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.provenance_service = provenance_service
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.extractor = BehavioralFeatureExtractor()
        self.trainer = BehavioralTrainer(device=str(self.device))

        # In-memory baseline cache: agent_id -> (model, scaler, metadata)
        self._baselines: Dict[
            str,
            Tuple[BehavioralAutoencoder, BehavioralStandardScaler, BehavioralBaselineMetadata],
        ] = {}

        if auto_seed_baselines:
            self._ensure_baseline_exists("PROCUREMENT-001")
            self._ensure_baseline_exists("FINANCE-001")

    def _ensure_baseline_exists(self, agent_id: str) -> None:
        """Load baseline from disk or train a fresh initial baseline if missing."""
        agent_dir = self.model_dir / agent_id
        if (
            (agent_dir / "autoencoder.pt").exists()
            and (agent_dir / "scaler.json").exists()
            and (agent_dir / "metadata.json").exists()
        ):
            self._load_baseline_from_disk(agent_id)
        else:
            # Generate synthetic normal training data and train baseline
            logger.info(f"Generating synthetic baseline for {agent_id}...")
            normal_data = generate_synthetic_normal_windows(
                agent_id=agent_id, num_windows=200, window_size=10
            )
            model, scaler, meta = self.trainer.train(
                agent_id=agent_id,
                normal_windows=normal_data,
                epochs=40,
                output_dir=self.model_dir,
            )
            self._baselines[agent_id] = (model, scaler, meta)

    def _load_baseline_from_disk(self, agent_id: str) -> bool:
        """Load serialized model, scaler, and metadata from disk."""
        agent_dir = self.model_dir / agent_id
        try:
            # 1. Metadata
            with open(agent_dir / "metadata.json", "r", encoding="utf-8") as f:
                meta_dict = json.load(f)
            meta = BehavioralBaselineMetadata.model_validate(meta_dict)

            # 2. Scaler
            scaler = BehavioralStandardScaler.load(agent_dir / "scaler.json")

            # 3. Model
            model = BehavioralAutoencoder(
                input_dim=meta.input_dim,
                latent_dim=meta.latent_dim,
            ).to(self.device)
            weights = torch.load(agent_dir / "autoencoder.pt", map_location=self.device)
            model.load_state_dict(weights)
            model.eval()

            self._baselines[agent_id] = (model, scaler, meta)
            logger.info(f"Loaded behavioral baseline for {agent_id} from {agent_dir}")
            return True
        except Exception as exc:
            logger.error(f"Failed loading behavioral baseline for {agent_id}: {exc}")
            return False

    def get_baseline_metadata(self, agent_id: str) -> Optional[BehavioralBaselineMetadata]:
        """Retrieve active baseline metadata for a given agent."""
        if agent_id not in self._baselines:
            self._ensure_baseline_exists(agent_id)
        if agent_id in self._baselines:
            return self._baselines[agent_id][2]
        return None

    def analyze_behavior(
        self, request: AnalyzeBehaviorRequest
    ) -> Tuple[BehavioralAnomalyResult, WardenEvent]:
        """Analyze an agent's behavioral window and compute reconstruction anomaly metrics."""
        start_time = time.perf_counter()
        tx_id = request.transaction_id
        agent_id = request.agent_id
        actions = request.recent_actions

        # Validate actions present
        if not actions:
            err_res = BehavioralAnomalyResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                window_size=0,
                anomaly_score=0.0,
                threshold=0.0,
                behavior_status=BehaviorStatus.UNAVAILABLE,
                evidence=["Empty behavioral window provided."],
                processing_time_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
            )
            ev = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_6_BEHAVIOR_ANOMALY,
                event_type=EventType.BEHAVIOR_ANALYSIS,
                status=EventStatus.ERROR,
                payload=err_res.model_dump(),
                metadata={"error": "Empty behavioral window"},
            )
            return err_res, ev

        # Ensure baseline is loaded
        if agent_id not in self._baselines:
            self._ensure_baseline_exists(agent_id)

        if agent_id not in self._baselines:
            # Fail closed: UNAVAILABLE
            err_res = BehavioralAnomalyResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                window_size=len(actions),
                anomaly_score=0.0,
                threshold=0.0,
                behavior_status=BehaviorStatus.UNAVAILABLE,
                evidence=[f"No behavioral baseline available for agent {agent_id}"],
                processing_time_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
            )
            ev = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_6_BEHAVIOR_ANOMALY,
                event_type=EventType.BEHAVIOR_ANALYSIS,
                status=EventStatus.FLAGGED,
                payload=err_res.model_dump(),
                metadata={"error": "Missing baseline"},
            )
            return err_res, ev

        model, scaler, meta = self._baselines[agent_id]

        try:
            # 1. Feature Extraction
            feat_vec, feat_summary = self.extractor.extract(actions)

            # 2. Scaling (never refitted during inference)
            scaled_vec = scaler.transform(feat_vec)

            # 3. Model Inference (Reconstruction Error)
            model.eval()
            mse_error, recon_vec = model.compute_reconstruction_error(scaled_vec)
            anomaly_score = float(mse_error)

            # 4. Threshold Comparison
            threshold = meta.threshold_value
            is_anomalous = anomaly_score > threshold

            evidence = []
            if is_anomalous:
                behavior_status = BehaviorStatus.ANOMALOUS
                evidence.append(
                    f"Reconstruction error ({anomaly_score:.4f}) exceeds baseline threshold ({threshold:.4f})."
                )
                # Check dominant feature divergences
                diffs = (scaled_vec - recon_vec) ** 2
                top_feature_idx = int(np.argmax(diffs))
                top_feature_name = self.extractor.feature_names[top_feature_idx]
                evidence.append(
                    f"Primary anomalous dimension: '{top_feature_name}' (Deviation: {diffs[top_feature_idx]:.2f})."
                )
            else:
                behavior_status = BehaviorStatus.NORMAL
                evidence.append(
                    f"Reconstruction error ({anomaly_score:.4f}) is within normal baseline ({threshold:.4f})."
                )

            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            result = BehavioralAnomalyResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                window_size=len(actions),
                model_name=meta.model_name,
                model_version=meta.model_version,
                baseline_version=meta.baseline_version,
                anomaly_score=round(anomaly_score, 4),
                threshold=round(threshold, 4),
                behavior_status=behavior_status,
                feature_summary={k: round(v, 4) for k, v in feat_summary.items()},
                evidence=evidence,
                processing_time_ms=latency_ms,
            )

            # 5. Provenance DAG Lineage Integration
            if self.provenance_service:
                try:
                    behav_node = LineageNode(
                        transaction_id=tx_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        metadata={
                            "layer": "LAYER_6_BEHAVIOR_ANOMALY",
                            "analysis_id": result.analysis_id,
                            "anomaly_score": result.anomaly_score,
                            "threshold": result.threshold,
                            "behavior_status": result.behavior_status.value,
                            "window_size": result.window_size,
                        },
                    )
                    self.provenance_service.lineage_graph.add_node(behav_node)
                except Exception as p_exc:
                    logger.warning(f"Failed attaching behavior node to DAG lineage: {p_exc}")

            # 6. Event Creation
            event_status = (
                EventStatus.FLAGGED if behavior_status == BehaviorStatus.ANOMALOUS else EventStatus.SUCCESS
            )
            event = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_6_BEHAVIOR_ANOMALY,
                event_type=EventType.BEHAVIOR_ANALYSIS,
                status=event_status,
                payload=result.model_dump(),
                metadata={"latency_ms": latency_ms},
            )

            return result, event

        except Exception as exc:
            logger.error(f"Behavioral analysis failed for {agent_id}: {exc}", exc_info=True)
            err_res = BehavioralAnomalyResult(
                transaction_id=tx_id,
                agent_id=agent_id,
                window_size=len(actions),
                anomaly_score=0.0,
                threshold=0.0,
                behavior_status=BehaviorStatus.ERROR,
                evidence=[f"Neural inference error: {str(exc)}"],
                processing_time_ms=round((time.perf_counter() - start_time) * 1000.0, 2),
            )
            err_ev = WardenEvent.create(
                transaction_id=tx_id,
                agent_id=agent_id,
                layer=WardenLayer.LAYER_6_BEHAVIOR_ANOMALY,
                event_type=EventType.BEHAVIOR_ANALYSIS,
                status=EventStatus.ERROR,
                payload=err_res.model_dump(),
                metadata={"error": str(exc)},
            )
            return err_res, err_ev
