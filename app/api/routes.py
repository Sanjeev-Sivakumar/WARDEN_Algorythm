"""API route definitions for WARDEN."""

from functools import lru_cache
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from app.core.exceptions import WardenValidationError
from app.models.behavior import (
    AnalyzeBehaviorRequest,
    BehavioralAnomalyResult,
    BehavioralBaselineMetadata,
)
from app.models.drift import (
    AnalyzeDriftRequest,
    BatchAnalyzeDriftRequest,
    BatchAnalyzeDriftResponse,
    SemanticDriftResult,
)
from app.models.fusion import (
    EvaluateRiskFusionRequest,
    RiskFusionResult,
)
from app.models.identity import AuthorizationResult, AuthorizeRequest
from app.models.intent import (
    CreateIntentRequest,
    IntentDNA,
    IntentSnapshot,
    UpdateIntentRequest,
)
from app.models.judge import JudgeRequest, JudgeResult
from app.models.pipeline import (
    PipelineMetrics,
    WardenDecision,
    WardenEvaluateRequest,
)
from app.models.policy import EvaluatePolicyRequest, PolicyResult
from app.models.provenance import (
    ActionLineageResponse,
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    CreateRelationshipRequest,
    LineageGraphResponse,
    LineageNode,
    ProvenanceRecord,
)
from app.models.shadow import (
    ShadowSimulationResult,
    SimulateActionRequest,
)
from app.models.visual import (
    VisualAnalysisResult,
    VisualReferenceImage,
)
from app.services.behavior.behavior_service import BehavioralMonitoringService
from app.services.drift.cache import IntentEmbeddingCache
from app.services.drift.drift_service import SemanticDriftService
from app.services.drift.embedding_service import (
    IEmbeddingService,
    SentenceTransformerEmbeddingService,
)
from app.services.fusion.fusion_service import RiskFusionService
from app.services.judge.judge_service import LLMJudgeService
from app.services.pipeline import WardenPipeline
from app.services.policy.policy_service import PolicyEnforcementService
from app.services.shadow.shadow_service import ShadowLedgerService
from app.services.health import HealthResponse, HealthService
from app.services.identity import IdentityGateService
from app.services.intent import IntentDNAService
from app.services.intent_registry import IIntentRegistry, InMemoryIntentRegistry
from app.services.lineage_graph import ILineageGraph, InMemoryLineageGraph
from app.services.provenance_service import ProvenanceLineageService
from app.services.provenance_store import IProvenanceStore, InMemoryProvenanceStore
from app.services.registry import IAgentRegistry, InMemoryAgentRegistry
from app.services.visual.phash_engine import (
    IVisualReferenceRegistry,
    InMemoryVisualReferenceRegistry,
)
from app.services.visual.visual_service import VisualFirewallService

router = APIRouter()


# ============================================================================
# SINGLETON PROVIDERS
# ============================================================================


@lru_cache(maxsize=1)
def get_shared_registry() -> IAgentRegistry:
    """Singleton provider for agent registry in runtime."""
    return InMemoryAgentRegistry(seed_defaults=True)


@lru_cache(maxsize=1)
def get_shared_intent_registry() -> IIntentRegistry:
    """Singleton provider for intent registry in runtime."""
    return InMemoryIntentRegistry(seed_defaults=True)


@lru_cache(maxsize=1)
def get_shared_provenance_store() -> IProvenanceStore:
    """Singleton provider for provenance store in runtime."""
    return InMemoryProvenanceStore()


@lru_cache(maxsize=1)
def get_shared_lineage_graph() -> ILineageGraph:
    """Singleton provider for lineage graph in runtime."""
    return InMemoryLineageGraph()


@lru_cache(maxsize=1)
def get_shared_reference_registry() -> IVisualReferenceRegistry:
    """Singleton provider for visual template reference registry in runtime."""
    return InMemoryVisualReferenceRegistry(seed_defaults=True)


@lru_cache(maxsize=1)
def get_shared_embedding_service() -> IEmbeddingService:
    """Singleton provider for sentence embedding service in runtime."""
    return SentenceTransformerEmbeddingService()


@lru_cache(maxsize=1)
def get_shared_embedding_cache() -> IntentEmbeddingCache:
    """Singleton provider for intent embedding cache in runtime."""
    return IntentEmbeddingCache()


def get_health_service() -> HealthService:
    """Dependency provider for HealthService."""
    return HealthService()


def get_identity_service(
    registry: IAgentRegistry = Depends(get_shared_registry),
) -> IdentityGateService:
    """Dependency provider for IdentityGateService."""
    return IdentityGateService(registry=registry)


def get_intent_service(
    intent_registry: IIntentRegistry = Depends(get_shared_intent_registry),
    agent_registry: IAgentRegistry = Depends(get_shared_registry),
) -> IntentDNAService:
    """Dependency provider for IntentDNAService."""
    return IntentDNAService(
        intent_registry=intent_registry,
        agent_registry=agent_registry,
    )


def get_provenance_service(
    provenance_store: IProvenanceStore = Depends(get_shared_provenance_store),
    lineage_graph: ILineageGraph = Depends(get_shared_lineage_graph),
    agent_registry: IAgentRegistry = Depends(get_shared_registry),
    intent_registry: IIntentRegistry = Depends(get_shared_intent_registry),
) -> ProvenanceLineageService:
    """Dependency provider for ProvenanceLineageService."""
    return ProvenanceLineageService(
        provenance_store=provenance_store,
        lineage_graph=lineage_graph,
        agent_registry=agent_registry,
        intent_registry=intent_registry,
    )


def get_visual_service(
    reference_registry: IVisualReferenceRegistry = Depends(
        get_shared_reference_registry
    ),
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> VisualFirewallService:
    """Dependency provider for VisualFirewallService."""
    return VisualFirewallService(
        reference_registry=reference_registry,
        provenance_service=provenance_service,
    )


def get_drift_service(
    agent_registry: IAgentRegistry = Depends(get_shared_registry),
    intent_registry: IIntentRegistry = Depends(get_shared_intent_registry),
    embedding_service: IEmbeddingService = Depends(get_shared_embedding_service),
    embedding_cache: IntentEmbeddingCache = Depends(get_shared_embedding_cache),
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> SemanticDriftService:
    """Dependency provider for SemanticDriftService."""
    return SemanticDriftService(
        agent_registry=agent_registry,
        intent_registry=intent_registry,
        embedding_service=embedding_service,
        embedding_cache=embedding_cache,
        provenance_service=provenance_service,
    )


@lru_cache(maxsize=1)
def get_shared_behavior_service() -> BehavioralMonitoringService:
    """Singleton provider for BehavioralMonitoringService."""
    return BehavioralMonitoringService()


def get_behavior_service(
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> BehavioralMonitoringService:
    """Dependency provider for BehavioralMonitoringService."""
    service = get_shared_behavior_service()
    service.provenance_service = provenance_service
    return service


@lru_cache(maxsize=1)
def get_shared_judge_service() -> LLMJudgeService:
    """Singleton provider for LLMJudgeService."""
    return LLMJudgeService()


def get_judge_service(
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> LLMJudgeService:
    """Dependency provider for LLMJudgeService."""
    service = get_shared_judge_service()
    service.provenance_service = provenance_service
    return service


@lru_cache(maxsize=1)
def get_shared_policy_service() -> PolicyEnforcementService:
    """Singleton provider for PolicyEnforcementService."""
    return PolicyEnforcementService()


def get_policy_service(
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> PolicyEnforcementService:
    """Dependency provider for PolicyEnforcementService."""
    service = get_shared_policy_service()
    service.provenance_service = provenance_service
    return service


@lru_cache(maxsize=1)
def get_shared_shadow_service() -> ShadowLedgerService:
    """Singleton provider for ShadowLedgerService."""
    return ShadowLedgerService()


def get_shadow_service(
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> ShadowLedgerService:
    """Dependency provider for ShadowLedgerService."""
    service = get_shared_shadow_service()
    service.provenance_service = provenance_service
    return service


@lru_cache(maxsize=1)
def get_shared_fusion_service() -> RiskFusionService:
    """Singleton provider for RiskFusionService."""
    return RiskFusionService()


def get_fusion_service(
    provenance_service: ProvenanceLineageService = Depends(get_provenance_service),
) -> RiskFusionService:
    """Dependency provider for RiskFusionService."""
    service = get_shared_fusion_service()
    service.provenance_service = provenance_service
    return service


@lru_cache(maxsize=1)
def get_shared_pipeline() -> WardenPipeline:
    """Singleton provider for WardenPipeline."""
    return WardenPipeline()


def get_pipeline() -> WardenPipeline:
    """Dependency provider for WardenPipeline."""
    return get_shared_pipeline()


# ============================================================================
# SYSTEM ROUTES
# ============================================================================


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    description="Returns the runtime operational status and version of WARDEN.",
    tags=["System"],
)
async def health_check(
    service: HealthService = Depends(get_health_service),
) -> HealthResponse:
    """Check system health status."""
    return service.get_health()


@router.get(
    "/",
    status_code=status.HTTP_200_OK,
    summary="Root Status",
    description="Returns basic service identifier.",
    tags=["System"],
)
async def root() -> dict:
    """Root endpoint for basic verification."""
    return {
        "service": "WARDEN",
        "description": "Runtime Governance Layer for Autonomous Financial Agents",
        "status": "READY",
    }


# ============================================================================
# LAYER 1: IDENTITY & AUTHORITY ROUTES
# ============================================================================


@router.post(
    "/identity/authorize",
    response_model=AuthorizationResult,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Agent Authorization",
    description="Evaluates agent identity, operational status, and permissions against requested action without executing the action.",
    tags=["Identity & Authority"],
)
async def authorize_agent(
    request: AuthorizeRequest,
    service: IdentityGateService = Depends(get_identity_service),
) -> AuthorizationResult:
    """Evaluate whether an agent is authorized to perform a requested action."""
    return service.authorize(request)


# ============================================================================
# LAYER 2: INTENT DNA ROUTES
# ============================================================================


@router.post(
    "/intent",
    response_model=IntentDNA,
    status_code=status.HTTP_201_CREATED,
    summary="Create Intent DNA",
    description="Establish a new baseline Intent DNA (Version 1) for a registered agent.",
    tags=["Intent DNA"],
)
async def create_intent(
    request: CreateIntentRequest,
    service: IntentDNAService = Depends(get_intent_service),
) -> IntentDNA:
    """Create a new Intent DNA record."""
    try:
        intent, _ = service.create_intent(request)
        return intent
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/intent/{intent_id}",
    response_model=IntentDNA,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Intent DNA",
    description="Retrieve an Intent DNA by ID. If version query parameter is provided, retrieves historical version.",
    tags=["Intent DNA"],
)
async def get_intent(
    intent_id: str,
    version: Optional[int] = Query(
        default=None, description="Optional specific historical version number"
    ),
    service: IntentDNAService = Depends(get_intent_service),
) -> IntentDNA:
    """Retrieve an Intent DNA."""
    intent = service.get_intent(intent_id, version=version)
    if not intent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Intent DNA '{intent_id}' (version: {version or 'active'}) not found.",
        )
    return intent


@router.get(
    "/intent/{intent_id}/versions",
    response_model=List[IntentDNA],
    status_code=status.HTTP_200_OK,
    summary="Retrieve Intent DNA Versions",
    description="Retrieve complete version history for a given Intent DNA.",
    tags=["Intent DNA"],
)
async def get_intent_versions(
    intent_id: str,
    service: IntentDNAService = Depends(get_intent_service),
) -> List[IntentDNA]:
    """Retrieve all historical versions of an Intent DNA."""
    versions = service.get_intent_versions(intent_id)
    if not versions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Intent DNA '{intent_id}' not found.",
        )
    return versions


@router.put(
    "/intent/{intent_id}",
    response_model=IntentDNA,
    status_code=status.HTTP_200_OK,
    summary="Update Intent DNA",
    description="Update an Intent DNA specification, producing a new immutable version.",
    tags=["Intent DNA"],
)
async def update_intent(
    intent_id: str,
    request: UpdateIntentRequest,
    service: IntentDNAService = Depends(get_intent_service),
) -> IntentDNA:
    """Update an existing Intent DNA and increment its version."""
    try:
        updated_intent, _ = service.update_intent(intent_id, request)
        return updated_intent
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.message,
        )


@router.get(
    "/agents/{agent_id}/intent",
    response_model=IntentDNA,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Active Agent Intent DNA",
    description="Retrieve the currently active Intent DNA for a given agent.",
    tags=["Intent DNA"],
)
async def get_agent_active_intent(
    agent_id: str,
    service: IntentDNAService = Depends(get_intent_service),
) -> IntentDNA:
    """Retrieve active Intent DNA for a specified agent."""
    intent = service.get_active_intent_for_agent(agent_id)
    if not intent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active Intent DNA found for agent '{agent_id}'.",
        )
    return intent


# ============================================================================
# LAYER 3: PROVENANCE & CAUSAL LINEAGE ROUTES
# ============================================================================


@router.post(
    "/provenance",
    response_model=ProvenanceRecord,
    status_code=status.HTTP_201_CREATED,
    summary="Record Provenance Source",
    description="Create a new source artifact provenance record.",
    tags=["Provenance & Lineage"],
)
async def record_provenance(
    request: CreateProvenanceRequest,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> ProvenanceRecord:
    """Record a source provenance artifact."""
    record, _ = service.record_provenance(request)
    return record


@router.get(
    "/provenance/{provenance_id}",
    response_model=ProvenanceRecord,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Provenance Record",
    description="Retrieve an existing provenance record by its ID.",
    tags=["Provenance & Lineage"],
)
async def get_provenance(
    provenance_id: str,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> ProvenanceRecord:
    """Retrieve provenance record."""
    record = service.get_provenance(provenance_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Provenance record '{provenance_id}' not found.",
        )
    return record


@router.post(
    "/lineage/nodes",
    response_model=LineageNode,
    status_code=status.HTTP_201_CREATED,
    summary="Create Lineage Node",
    description="Insert a new event, observation, or transformation node into the causal lineage DAG.",
    tags=["Provenance & Lineage"],
)
async def create_lineage_node(
    request: CreateLineageNodeRequest,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> LineageNode:
    """Create a lineage node in the causal graph."""
    try:
        node, _ = service.create_lineage_node(request)
        return node
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.post(
    "/lineage/relationships",
    status_code=status.HTTP_201_CREATED,
    summary="Create Causal Relationship",
    description="Establish an explicit parent-child causal edge with cycle detection.",
    tags=["Provenance & Lineage"],
)
async def create_relationship(
    request: CreateRelationshipRequest,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> dict:
    """Create a parent-child relationship in the lineage DAG."""
    try:
        service.add_relationship(request)
        return {
            "status": "success",
            "message": f"Relationship '{request.parent_node_id}' -> '{request.child_node_id}' established.",
        }
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/lineage/{transaction_id}",
    response_model=LineageGraphResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Transaction Lineage",
    description="Retrieve all lineage nodes and roots/leaves for a given transaction.",
    tags=["Provenance & Lineage"],
)
async def get_transaction_lineage(
    transaction_id: str,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> LineageGraphResponse:
    """Retrieve full transaction lineage."""
    return service.get_transaction_lineage(transaction_id)


@router.get(
    "/lineage/action/{node_id}",
    response_model=ActionLineageResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Action Causal Lineage",
    description="Reconstruct the complete causal chain of ancestors leading to a specific action node.",
    tags=["Provenance & Lineage"],
)
async def get_action_lineage(
    node_id: str,
    service: ProvenanceLineageService = Depends(get_provenance_service),
) -> ActionLineageResponse:
    """Reconstruct action causal chain."""
    try:
        return service.get_action_lineage(node_id)
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.message,
        )


# ============================================================================
# LAYER 4: VISUAL PROVENANCE FIREWALL ROUTES
# ============================================================================


@router.post(
    "/visual/analyze",
    response_model=VisualAnalysisResult,
    status_code=status.HTTP_200_OK,
    summary="Analyze Visual Input",
    description="Performs multi-modal visual forensic inspection (TrOCR, enhanced differential OCR, ELA, and pHash) on an untrusted image document.",
    tags=["Visual Provenance Firewall"],
)
async def analyze_visual_document(
    file: UploadFile = File(..., description="Uploaded image file (PNG, JPEG, WEBP)"),
    transaction_id: str = Form(..., description="Correlation transaction ID"),
    agent_id: str = Form(default="SYSTEM", description="Associated agent ID"),
    service: VisualFirewallService = Depends(get_visual_service),
) -> VisualAnalysisResult:
    """Inspect and generate forensic evidence for an untrusted visual document."""
    try:
        content = await file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Uploaded image file is empty.",
            )
        result, _ = service.analyze_image(
            image_input=content,
            transaction_id=transaction_id,
            agent_id=agent_id,
            metadata={"filename": file.filename, "content_type": file.content_type},
        )
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.post(
    "/visual/references",
    response_model=VisualReferenceImage,
    status_code=status.HTTP_201_CREATED,
    summary="Register Reference Template",
    description="Register a verified template reference for perceptual hash matching.",
    tags=["Visual Provenance Firewall"],
)
async def register_visual_reference(
    reference: VisualReferenceImage,
    registry: IVisualReferenceRegistry = Depends(get_shared_reference_registry),
) -> VisualReferenceImage:
    """Register a new template perceptual hash reference."""
    return registry.register_reference(reference)


@router.get(
    "/visual/references",
    response_model=List[VisualReferenceImage],
    status_code=status.HTTP_200_OK,
    summary="List Reference Templates",
    description="List all registered template perceptual hash baselines.",
    tags=["Visual Provenance Firewall"],
)
async def list_visual_references(
    registry: IVisualReferenceRegistry = Depends(get_shared_reference_registry),
) -> List[VisualReferenceImage]:
    """Retrieve all template references."""
    return registry.list_references()


# ============================================================================
# LAYER 5: SEMANTIC INTENT DRIFT ROUTES
# ============================================================================


@router.post(
    "/intent-drift/analyze",
    response_model=SemanticDriftResult,
    status_code=status.HTTP_200_OK,
    summary="Analyze Semantic Intent Drift",
    description="Evaluates semantic cosine similarity between an agent's proposed action and its declared Intent DNA baseline.",
    tags=["Semantic Intent Drift"],
)
async def analyze_intent_drift(
    request: AnalyzeDriftRequest,
    service: SemanticDriftService = Depends(get_drift_service),
) -> SemanticDriftResult:
    """Analyze semantic alignment for a single action."""
    try:
        result, _ = service.analyze_drift(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.post(
    "/intent-drift/batch",
    response_model=BatchAnalyzeDriftResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch Analyze Semantic Intent Drift",
    description="Evaluates multiple proposed actions in batch against an agent's Intent DNA.",
    tags=["Semantic Intent Drift"],
)
async def batch_analyze_intent_drift(
    request: BatchAnalyzeDriftRequest,
    service: SemanticDriftService = Depends(get_drift_service),
) -> BatchAnalyzeDriftResponse:
    """Batch analyze semantic alignment for multiple actions."""
    try:
        return service.batch_analyze_drift(request)
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


# ============================================================================
# LAYER 6: BEHAVIORAL MONITORING & ANOMALY DETECTION ROUTES
# ============================================================================


@router.post(
    "/behavior/analyze",
    response_model=BehavioralAnomalyResult,
    status_code=status.HTTP_200_OK,
    summary="Analyze Agent Behavioral Window",
    description="Evaluates an agent's recent action sequence using an unsupervised neural autoencoder to detect velocity, monetary, temporal, and tool anomalies.",
    tags=["Behavioral Monitoring"],
)
async def analyze_behavior(
    request: AnalyzeBehaviorRequest,
    service: BehavioralMonitoringService = Depends(get_behavior_service),
) -> BehavioralAnomalyResult:
    """Analyze temporal behavioral anomaly for an agent window."""
    try:
        result, _ = service.analyze_behavior(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/behavior/baselines/{agent_id}",
    response_model=BehavioralBaselineMetadata,
    status_code=status.HTTP_200_OK,
    summary="Get Agent Behavioral Baseline Metadata",
    description="Retrieves the active autoencoder baseline metadata and calibrated anomaly threshold for an agent.",
    tags=["Behavioral Monitoring"],
)
async def get_behavior_baseline(
    agent_id: str,
    service: BehavioralMonitoringService = Depends(get_behavior_service),
) -> BehavioralBaselineMetadata:
    """Retrieve behavioral baseline metadata."""
    meta = service.get_baseline_metadata(agent_id)
    if meta is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No behavioral baseline found for agent '{agent_id}'.",
        )
    return meta


# ============================================================================
# LAYER 7: CONTEXTUAL LLM JUDGE ROUTES
# ============================================================================


@router.post(
    "/judge/evaluate",
    response_model=JudgeResult,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Multi-Layer Governance Evidence via LLM Judge",
    description="Synthesizes evidence from upstream layers to produce contextual security reasoning, threat concerns, and recommendations.",
    tags=["Contextual LLM Judge"],
)
async def evaluate_judge(
    request: JudgeRequest,
    service: LLMJudgeService = Depends(get_judge_service),
) -> JudgeResult:
    """Contextually evaluate security evidence using the LLM Judge."""
    try:
        result, _ = service.evaluate_context(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


# ============================================================================
# LAYER 8: DETERMINISTIC POLICY ENFORCEMENT ROUTES
# ============================================================================


@router.post(
    "/policy/evaluate",
    response_model=PolicyResult,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Deterministic Security Policy",
    description="Evaluates hard Rego policy rules over normalized evidence from Pillars 1–7 to produce deterministic enforcement decisions.",
    tags=["Deterministic Policy Engine"],
)
async def evaluate_policy(
    request: EvaluatePolicyRequest,
    service: PolicyEnforcementService = Depends(get_policy_service),
) -> PolicyResult:
    """Deterministically evaluate security policy."""
    try:
        result, _ = service.evaluate_policy(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/policy/health",
    status_code=status.HTTP_200_OK,
    summary="Policy Engine Health Check",
    description="Checks the availability and operational readiness of the deterministic policy engine.",
    tags=["Deterministic Policy Engine"],
)
async def policy_health(
    service: PolicyEnforcementService = Depends(get_policy_service),
) -> dict:
    """Check policy engine operational status."""
    is_healthy = service.check_health()
    return {
        "status": "HEALTHY" if is_healthy else "UNAVAILABLE",
        "policy_version": service.policy_version,
        "engine": "RegoPolicyEngine",
    }


# ============================================================================
# LAYER 9: SHADOW LEDGER / TRANSACTION SIMULATION ROUTES
# ============================================================================


@router.post(
    "/shadow-ledger/simulate",
    response_model=ShadowSimulationResult,
    status_code=status.HTTP_200_OK,
    summary="Simulate Action in Isolated Shadow Ledger",
    description="Executes safe pre-execution sandbox modeling of proposed actions without real-world side effects.",
    tags=["Shadow Ledger Simulation"],
)
async def simulate_shadow_action(
    request: SimulateActionRequest,
    service: ShadowLedgerService = Depends(get_shadow_service),
) -> ShadowSimulationResult:
    """Simulate proposed action in sandbox shadow state."""
    try:
        result, _ = service.simulate_action(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/shadow-ledger/state",
    status_code=status.HTTP_200_OK,
    summary="Get Baseline Simulation State Snapshot",
    description="Retrieves a read-only copy of the baseline accounts, records, and permissions state.",
    tags=["Shadow Ledger Simulation"],
)
async def get_shadow_state(
    service: ShadowLedgerService = Depends(get_shadow_service),
) -> dict:
    """Get baseline state snapshot."""
    return service.get_state_snapshot()


# ============================================================================
# LAYER 10: RISK FUSION & FINAL GOVERNANCE DECISION ROUTES
# ============================================================================


@router.post(
    "/risk-fusion/evaluate",
    response_model=RiskFusionResult,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Multi-Pillar Risk Fusion",
    description="Synthesizes evidence from all 9 upstream pillars to compute normalized risk, impact severity, and final decision.",
    tags=["Risk Fusion & Final Governance"],
)
async def evaluate_risk_fusion(
    request: EvaluateRiskFusionRequest,
    service: RiskFusionService = Depends(get_fusion_service),
) -> RiskFusionResult:
    """Evaluate multi-pillar risk fusion."""
    try:
        result, _ = service.evaluate_fusion(request)
        return result
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/risk-fusion/config",
    status_code=status.HTTP_200_OK,
    summary="Get Risk Fusion Configuration",
    description="Retrieves active weights, thresholds, and policy version for the risk fusion model.",
    tags=["Risk Fusion & Final Governance"],
)
async def get_risk_fusion_config(
    service: RiskFusionService = Depends(get_fusion_service),
) -> dict:
    """Get active risk fusion weights and thresholds."""
    return {
        "fusion_policy_version": service.fusion_policy_version,
        "weights": {
            "semantic": service.settings.fusion_weight_semantic,
            "behavior": service.settings.fusion_weight_behavior,
            "provenance": service.settings.fusion_weight_provenance,
            "judge": service.settings.fusion_weight_judge,
            "impact": service.settings.fusion_weight_impact,
        },
        "thresholds": {
            "allow_max": service.settings.fusion_threshold_allow,
            "review_max": service.settings.fusion_threshold_review,
        },
    }


# ============================================================================
# END-TO-END CENTRAL PIPELINE ORCHESTRATOR ROUTES
# ============================================================================


@router.post(
    "/warden/evaluate",
    response_model=WardenDecision,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Action through Complete 10-Pillar WARDEN Pipeline",
    description="Executes the full end-to-end WARDEN governance pipeline in sequence across all 10 pillars.",
    tags=["Central Pipeline Orchestration"],
)
async def evaluate_warden_pipeline(
    request: WardenEvaluateRequest,
    pipeline: WardenPipeline = Depends(get_pipeline),
) -> WardenDecision:
    """Evaluate action through the complete 10-pillar WARDEN pipeline."""
    try:
        return pipeline.evaluate_pipeline(request)
    except WardenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.message,
        )


@router.get(
    "/warden/metrics",
    response_model=PipelineMetrics,
    status_code=status.HTTP_200_OK,
    summary="Get Runtime Pipeline Telemetry and Metrics",
    description="Retrieves live counters, latency metrics, and threat counts across the 10-pillar pipeline.",
    tags=["Central Pipeline Orchestration"],
)
async def get_warden_metrics(
    pipeline: WardenPipeline = Depends(get_pipeline),
) -> PipelineMetrics:
    """Retrieve runtime pipeline metrics."""
    return pipeline.metrics
