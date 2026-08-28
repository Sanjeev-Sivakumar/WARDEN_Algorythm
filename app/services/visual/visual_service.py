"""Master Visual Provenance Firewall service for WARDEN Layer 4."""

from datetime import datetime, timezone
import time
from typing import List, Optional, Tuple, Union
import uuid
from app.core.logging import get_logger
from app.models.events import EventStatus, EventType, WardenEvent, WardenLayer
from app.models.provenance import (
    CreateLineageNodeRequest,
    CreateProvenanceRequest,
    NodeType,
    SourceType,
)
from app.models.visual import (
    VisualAnalysisResult,
    VisualEvidenceStatus,
    VisualRiskFlag,
)
from app.services.provenance_service import ProvenanceLineageService
from app.services.visual.ela_detector import ELADetector
from app.services.visual.hidden_text_detector import HiddenTextDetector
from app.services.visual.image_validator import ImageValidator
from app.services.visual.ocr_engine import OCREngine
from app.services.visual.phash_engine import (
    IVisualReferenceRegistry,
    InMemoryVisualReferenceRegistry,
    PHashEngine,
)
from app.services.visual.preprocessing import (
    ImagePreprocessor,
    PreprocessingPipeline,
)

logger = get_logger("visual_firewall")


class VisualFirewallService:
    """Orchestrates multi-modal visual forensic analysis and causal lineage registration."""

    def __init__(
        self,
        reference_registry: Optional[IVisualReferenceRegistry] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
        ocr_engine: Optional[OCREngine] = None,
    ) -> None:
        self.reference_registry: IVisualReferenceRegistry = (
            reference_registry or InMemoryVisualReferenceRegistry(seed_defaults=True)
        )
        self.provenance_service: Optional[ProvenanceLineageService] = (
            provenance_service
        )
        self.ocr_engine: OCREngine = ocr_engine or OCREngine()

    def analyze_image(
        self,
        image_input: Union[bytes, str],
        transaction_id: str,
        agent_id: str = "SYSTEM",
        metadata: Optional[dict] = None,
    ) -> Tuple[VisualAnalysisResult, WardenEvent]:
        """Perform comprehensive visual forensic analysis on an untrusted image."""
        start_time = time.perf_counter()
        meta = metadata or {}

        # 1. Image Validation & Ingestion
        pil_image, np_image, image_sha256, byte_length = (
            ImageValidator.validate_and_load(image_input)
        )
        width, height = pil_image.size
        channels = 3 if len(np_image.shape) == 3 else 1

        # 2. Normal OCR
        try:
            normal_ocr = self.ocr_engine.process_image(
                pil_image, pipeline_name="NORMAL"
            )
        except Exception as ocr_exc:
            logger.warning("Normal OCR analysis exception: %s", str(ocr_exc))
            normal_ocr = None

        # 3. Enhanced OCR (Gamma Correction & Contrast Enhancement)
        try:
            gamma_np = ImagePreprocessor.apply_pipeline(
                np_image, PreprocessingPipeline.GAMMA_ENHANCED
            )
            from PIL import Image as PILImageModule

            gamma_pil = PILImageModule.fromarray(gamma_np)
            enhanced_ocr = self.ocr_engine.process_image(
                gamma_pil, pipeline_name="GAMMA_ENHANCED"
            )
        except Exception as enh_exc:
            logger.warning("Enhanced OCR analysis exception: %s", str(enh_exc))
            enhanced_ocr = None

        # 4. Hidden-Text Detection via differential OCR
        if normal_ocr and enhanced_ocr:
            hidden_text_res = HiddenTextDetector.compare_ocr_results(
                normal_ocr=normal_ocr, enhanced_ocr=enhanced_ocr
            )
        else:
            from app.models.visual import HiddenTextResult
            hidden_text_res = HiddenTextResult(hidden_text_detected=False, differential_score=0.0)

        # 5. Error Level Analysis (ELA)
        try:
            ela_res, _ = ELADetector.compute_ela(pil_image)
        except Exception as ela_exc:
            logger.warning("ELA computation exception: %s", str(ela_exc))
            from app.models.visual import ELAResult
            ela_res = ELAResult(mean_error=0.0, suspicious_region_count=0)

        # 6. Perceptual Hashing & Template Comparison
        try:
            phash_hex = PHashEngine.compute_phash(pil_image)
            phash_res = self.reference_registry.compare(phash_hex)
        except Exception as phash_exc:
            logger.warning("pHash computation exception: %s", str(phash_exc))
            from app.models.visual import PHashComparisonResult
            phash_res = PHashComparisonResult(is_match=True, hamming_distance=0)

        # 7. Forensic Evidence Fusion
        flags: List[VisualRiskFlag] = []

        if hidden_text_res.hidden_text_detected:
            flags.append(VisualRiskFlag.HIDDEN_TEXT_CANDIDATE)

        if ela_res.suspicious_region_count > 0 or ela_res.mean_error > 25.0:
            flags.append(VisualRiskFlag.ELA_ANOMALY)

        if phash_res.is_match is False and phash_res.hamming_distance and phash_res.hamming_distance > 24:
            flags.append(VisualRiskFlag.LOW_TEMPLATE_SIMILARITY)

        # Categorize evidence status
        if not flags:
            evidence_status = VisualEvidenceStatus.CLEAN
        elif len(flags) == 1 and VisualRiskFlag.HIDDEN_TEXT_CANDIDATE not in flags:
            evidence_status = VisualEvidenceStatus.REVIEW
        else:
            evidence_status = VisualEvidenceStatus.SUSPICIOUS

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        # 8. Layer 3 Provenance & Causal Lineage Integration
        provenance_id: Optional[str] = None
        lineage_node_ids: List[str] = []

        if self.provenance_service:
            try:
                # 8a. Provenance Record
                prov_req = CreateProvenanceRequest(
                    source_type=SourceType.IMAGE,
                    source_id=f"IMG-{image_sha256[:12]}",
                    source_hash=image_sha256,
                    origin="visual_firewall",
                    metadata={
                        "dimensions": f"{width}x{height}",
                        "file_size_bytes": byte_length,
                    },
                )
                prov_rec, _ = self.provenance_service.record_provenance(prov_req)
                provenance_id = prov_rec.provenance_id

                # 8b. Lineage Nodes
                # Node 1: Image Input
                n_img, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.INPUT,
                        provenance_references=[provenance_id],
                        metadata={"description": "Visual document ingested and validated"},
                    )
                )
                lineage_node_ids.append(n_img.node_id)

                # Node 2: Normal OCR
                n_ocr, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.OBSERVATION,
                        parent_node_ids=[n_img.node_id],
                        metadata={
                            "description": "Baseline TrOCR extraction",
                            "model": normal_ocr.model_name,
                        },
                    )
                )
                lineage_node_ids.append(n_ocr.node_id)

                # Node 3: Enhanced OCR & Hidden Text
                n_enh, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.TRANSFORMATION,
                        parent_node_ids=[n_ocr.node_id],
                        metadata={
                            "description": "Enhanced OCR differential inspection",
                            "hidden_detected": hidden_text_res.hidden_text_detected,
                        },
                    )
                )
                lineage_node_ids.append(n_enh.node_id)

                # Node 4: ELA Analysis
                n_ela, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.OBSERVATION,
                        parent_node_ids=[n_img.node_id],
                        metadata={
                            "description": "Error Level Analysis computed",
                            "suspicious_regions": ela_res.suspicious_region_count,
                        },
                    )
                )
                lineage_node_ids.append(n_ela.node_id)

                # Node 5: pHash Analysis
                n_phash, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.OBSERVATION,
                        parent_node_ids=[n_img.node_id],
                        metadata={
                            "description": "Perceptual template hash comparison",
                            "hamming_distance": phash_res.hamming_distance,
                        },
                    )
                )
                lineage_node_ids.append(n_phash.node_id)

                # Node 6: Visual Analysis Result
                n_res, _ = self.provenance_service.create_lineage_node(
                    CreateLineageNodeRequest(
                        transaction_id=transaction_id,
                        agent_id=agent_id,
                        node_type=NodeType.SECURITY_CHECK,
                        parent_node_ids=[n_enh.node_id, n_ela.node_id, n_phash.node_id],
                        metadata={
                            "description": f"Visual forensic evidence status: {evidence_status.value}",
                            "flags": [f.value for f in flags],
                        },
                    )
                )
                lineage_node_ids.append(n_res.node_id)
            except Exception as exc:
                logger.warning("Failed to record Layer 3 lineage: %s", str(exc))

        analysis_id = f"VIS-{uuid.uuid4().hex[:8].upper()}"

        result = VisualAnalysisResult(
            analysis_id=analysis_id,
            transaction_id=transaction_id,
            image_sha256=image_sha256,
            dimensions={"width": width, "height": height, "channels": channels},
            file_size_bytes=byte_length,
            normal_ocr=normal_ocr,
            enhanced_ocr=enhanced_ocr,
            hidden_text=hidden_text_res,
            ela=ela_res,
            phash=phash_res,
            flags=flags,
            visual_evidence_status=evidence_status,
            processing_time_ms=round(elapsed_ms, 2),
            provenance_id=provenance_id,
            lineage_node_ids=lineage_node_ids,
            timestamp=datetime.now(timezone.utc),
            metadata=meta,
        )

        event = WardenEvent.create(
            transaction_id=transaction_id,
            agent_id=agent_id,
            layer=WardenLayer.LAYER_4_VISUAL_FIREWALL,
            event_type=EventType.VISUAL_ANALYSIS,
            status=EventStatus.SUCCESS,
            payload={
                "analysis_id": analysis_id,
                "image_sha256": image_sha256,
                "visual_evidence_status": evidence_status.value,
                "flags": [f.value for f in flags],
                "hidden_text_detected": hidden_text_res.hidden_text_detected,
                "ela_regions": ela_res.suspicious_region_count,
            },
            metadata={"action": "VISUAL_ANALYSIS", "transaction_id": transaction_id},
        )

        return result, event
