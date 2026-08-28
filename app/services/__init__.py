"""Services module exports."""

from app.services.drift import (
    ActionRepresentationBuilder,
    IEmbeddingService,
    IntentEmbeddingCache,
    IntentRepresentationBuilder,
    SemanticDriftService,
    SentenceTransformerEmbeddingService,
)
from app.services.health import HealthResponse, HealthService
from app.services.identity import IdentityGateService
from app.services.intent import IntentDNAService
from app.services.intent_registry import (
    IIntentRegistry,
    InMemoryIntentRegistry,
    IntentRegistryError,
)
from app.services.lineage_graph import ILineageGraph, InMemoryLineageGraph
from app.services.pipeline import PipelineResult, WardenEngine
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import (
    IProvenanceStore,
    InMemoryProvenanceStore,
    ProvenanceStoreError,
)
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry, RegistryError
from app.services.session_store import (
    SessionMetrics,
    TransactionRecord,
    WardenSessionStore,
)
from app.services.visual import (
    ELADetector,
    HiddenTextDetector,
    ImagePreprocessor,
    ImageValidator,
    InMemoryVisualReferenceRegistry,
    IVisualReferenceRegistry,
    OCREngine,
    PHashEngine,
    PreprocessingPipeline,
    VisualFirewallService,
)

__all__ = [
    "HealthResponse",
    "HealthService",
    "IAgentRegistry",
    "InMemoryAgentRegistry",
    "RegistryError",
    "IdentityGateService",
    "IIntentRegistry",
    "InMemoryIntentRegistry",
    "IntentRegistryError",
    "IntentDNAService",
    "IProvenanceStore",
    "InMemoryProvenanceStore",
    "ProvenanceStoreError",
    "ILineageGraph",
    "InMemoryLineageGraph",
    "ProvenanceLineageService",
    "ImageValidator",
    "ImagePreprocessor",
    "PreprocessingPipeline",
    "OCREngine",
    "HiddenTextDetector",
    "ELADetector",
    "PHashEngine",
    "IVisualReferenceRegistry",
    "InMemoryVisualReferenceRegistry",
    "VisualFirewallService",
    "IntentRepresentationBuilder",
    "ActionRepresentationBuilder",
    "IEmbeddingService",
    "SentenceTransformerEmbeddingService",
    "IntentEmbeddingCache",
    "SemanticDriftService",
    "WardenEngine",
    "PipelineResult",
    "WardenSessionStore",
    "TransactionRecord",
    "SessionMetrics",
]
