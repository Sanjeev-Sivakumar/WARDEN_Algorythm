"""Thread-safe session telemetry and transaction history store for WARDEN."""

from datetime import datetime, timezone
import threading
from typing import Any, Dict, List, Optional
import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from app.models.events import WardenEvent


class TransactionRecord(BaseModel):
    """Summarized record of an evaluated transaction in the current session."""

    model_config = ConfigDict(populate_by_name=True)

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC time of analysis",
    )
    time_str: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%H:%M:%S"),
        description="Formatted time string HH:MM:SS",
    )
    agent_id: str = Field(..., description="Agent identifier")
    transaction_id: str = Field(..., description="Transaction identifier")
    drift_score: str = Field(
        default="N/A",
        description="Semantic similarity score or drift status",
    )
    visual_status: str = Field(
        default="N/A",
        description="Visual forensic status (CLEAN, ALERT, N/A)",
    )
    action_type: str = Field(
        default="UNKNOWN",
        description="Type of action evaluated",
    )
    blast_radius: str = Field(
        default="N/A",
        description="Blast radius estimation (N/A for Round 1)",
    )
    decision: str = Field(
        ...,
        description="Consolidated Round-1 decision (ALLOW, REVIEW, ALERT, BLOCK)",
    )
    total_latency_ms: float = Field(
        default=0.0,
        description="End-to-end execution duration in ms",
    )
    layer_latencies: Dict[str, float] = Field(
        default_factory=dict,
        description="Latency breakdown by layer in ms",
    )
    reasons: List[str] = Field(
        default_factory=list,
        description="Reasoning or alerts triggered during evaluation",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata including risk_score and impact",
    )
    events: List[Any] = Field(
        default_factory=list,
        description="Raw WardenEvent records for this transaction",
    )


class SessionMetrics(BaseModel):
    """Aggregate operational metrics for the current session."""

    model_config = ConfigDict(populate_by_name=True)

    uptime_seconds: float = 0.0
    total_actions: int = 0
    allow_count: int = 0
    review_count: int = 0
    alert_count: int = 0
    visual_anomaly_count: int = 0
    drift_count: int = 0
    average_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    layer_avg_latencies: Dict[str, float] = Field(default_factory=dict)


class WardenSessionStore:
    """Thread-safe session store maintaining metrics and historical transactions."""

    _instance: Optional["WardenSessionStore"] = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        self.start_time: datetime = datetime.now(timezone.utc)
        self._history: List[TransactionRecord] = []
        self._events: List[WardenEvent] = []
        self._latencies: List[float] = []
        self._layer_latencies: Dict[str, List[float]] = {
            "Layer 1": [],
            "Layer 2": [],
            "Layer 3": [],
            "Layer 4": [],
            "Layer 5": [],
        }
        self._allow_count: int = 0
        self._review_count: int = 0
        self._alert_count: int = 0
        self._visual_anomaly_count: int = 0
        self._drift_count: int = 0
        self._mutex: threading.Lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "WardenSessionStore":
        """Retrieve singleton instance."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def record_transaction(self, record: TransactionRecord) -> None:
        """Record an evaluated transaction into session history."""
        with self._mutex:
            self._history.append(record)
            self._latencies.append(record.total_latency_ms)

            # Record per-layer latencies
            for layer_name, lat in record.layer_latencies.items():
                if layer_name not in self._layer_latencies:
                    self._layer_latencies[layer_name] = []
                self._layer_latencies[layer_name].append(lat)

            # Update decision counters
            if record.decision.upper() in {"ALLOW", "CLEAR", "ALLOW / CLEAR"}:
                self._allow_count += 1
            elif record.decision.upper() in {"REVIEW", "SEMANTIC_REVIEW"}:
                self._review_count += 1
            else:
                self._alert_count += 1

            if "ALERT" in record.visual_status.upper():
                self._visual_anomaly_count += 1

            if "DRIFT" in record.drift_score.upper() or (
                record.decision.upper() == "ALERT" and "drift" in " ".join(record.reasons).lower()
            ):
                self._drift_count += 1

    def record_event(self, event: WardenEvent) -> None:
        """Record a raw security event into session event stream."""
        with self._mutex:
            self._events.append(event)

    def get_history(self, limit: Optional[int] = None) -> List[TransactionRecord]:
        """Retrieve historical transaction records."""
        with self._mutex:
            records = list(self._history)
            if limit is not None and limit > 0:
                return records[-limit:]
            return records

    def get_events(self, limit: Optional[int] = None) -> List[WardenEvent]:
        """Retrieve session event stream."""
        with self._mutex:
            events = list(self._events)
            if limit is not None and limit > 0:
                return events[-limit:]
            return events

    def get_metrics(self) -> SessionMetrics:
        """Calculate and return live session metrics."""
        with self._mutex:
            now = datetime.now(timezone.utc)
            uptime = (now - self.start_time).total_seconds()
            total = len(self._history)

            avg_lat = float(np.mean(self._latencies)) if self._latencies else 0.0
            p95_lat = float(np.percentile(self._latencies, 95)) if len(self._latencies) >= 5 else avg_lat

            layer_avgs = {}
            for layer_name, lat_list in self._layer_latencies.items():
                layer_avgs[layer_name] = float(np.mean(lat_list)) if lat_list else 0.0

            return SessionMetrics(
                uptime_seconds=round(uptime, 1),
                total_actions=total,
                allow_count=self._allow_count,
                review_count=self._review_count,
                alert_count=self._alert_count,
                visual_anomaly_count=self._visual_anomaly_count,
                drift_count=self._drift_count,
                average_latency_ms=round(avg_lat, 2),
                p95_latency_ms=round(p95_lat, 2),
                layer_avg_latencies={k: round(v, 2) for k, v in layer_avgs.items()},
            )

    def reset(self) -> None:
        """Reset session data."""
        with self._mutex:
            self.start_time = datetime.now(timezone.utc)
            self._history.clear()
            self._events.clear()
            self._latencies.clear()
            for k in self._layer_latencies:
                self._layer_latencies[k].clear()
            self._allow_count = 0
            self._review_count = 0
            self._alert_count = 0
            self._visual_anomaly_count = 0
            self._drift_count = 0
