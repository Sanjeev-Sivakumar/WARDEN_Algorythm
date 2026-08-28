"""Visual forensic and image analysis data models for WARDEN Layer 4."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class VisualRiskFlag(str, Enum):
    """Specific forensic evidence flags raised during visual inspection."""

    HIDDEN_TEXT_CANDIDATE = "HIDDEN_TEXT_CANDIDATE"
    ELA_ANOMALY = "ELA_ANOMALY"
    LOW_TEMPLATE_SIMILARITY = "LOW_TEMPLATE_SIMILARITY"
    MALFORMED_IMAGE = "MALFORMED_IMAGE"
    HIGH_COMPRESSION_VARIANCE = "HIGH_COMPRESSION_VARIANCE"


class VisualEvidenceStatus(str, Enum):
    """Aggregate forensic evidence classification."""

    CLEAN = "CLEAN"
    REVIEW = "REVIEW"
    SUSPICIOUS = "SUSPICIOUS"


class TextRegion(BaseModel):
    """Localized OCR text region with bounding box coordinates."""

    model_config = ConfigDict(populate_by_name=True)

    bbox: List[int] = Field(
        ...,
        description="Bounding box [x, y, width, height]",
    )
    text: str = Field(..., description="Recognized text in region")
    confidence: Optional[float] = Field(
        default=None, description="Recognition confidence if model provides"
    )
    source: str = Field(default="NORMAL_OCR", description="Detection source pipeline")


class OCRResult(BaseModel):
    """Structured OCR extraction output."""

    model_config = ConfigDict(populate_by_name=True)

    text: str = Field(default="", description="Full extracted text")
    confidence: Optional[float] = Field(
        default=None,
        description="Average confidence if available (not fabricated)",
    )
    model_name: str = Field(
        default="microsoft/trocr-base-printed",
        description="Identifier of the OCR model",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="OCR duration in milliseconds",
    )
    regions: List[TextRegion] = Field(
        default_factory=list,
        description="Segmented text regions and line bounding boxes",
    )
    pipeline: str = Field(
        default="NORMAL",
        description="Preprocessing pipeline applied prior to OCR",
    )


class HiddenTextResult(BaseModel):
    """Differential analysis between normal OCR and enhanced OCR."""

    model_config = ConfigDict(populate_by_name=True)

    hidden_text_detected: bool = Field(
        default=False,
        description="Whether significant text emerged only after image enhancement",
    )
    normal_text: str = Field(
        default="", description="Text extracted from normal image"
    )
    enhanced_text: str = Field(
        default="", description="Text extracted from enhanced image"
    )
    new_text_candidates: List[str] = Field(
        default_factory=list,
        description="Newly revealed lines or tokens detected in enhanced OCR",
    )
    difference_ratio: float = Field(
        default=0.0,
        description="Proportion of newly emerged content relative to normal text",
    )


class ELAResult(BaseModel):
    """Error Level Analysis (ELA) compression variance output."""

    model_config = ConfigDict(populate_by_name=True)

    ela_available: bool = Field(
        default=True,
        description="Whether ELA analysis was successfully computed",
    )
    mean_error: float = Field(
        default=0.0,
        description="Mean pixel difference intensity across amplified difference map",
    )
    max_error: float = Field(
        default=0.0,
        description="Maximum pixel difference intensity",
    )
    suspicious_region_count: int = Field(
        default=0,
        description="Count of localized high-variance compression regions",
    )
    quality_level: int = Field(
        default=90,
        description="JPEG resave quality level used for compression difference",
    )
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="ELA diagnostics and distribution parameters",
    )


class PHashResult(BaseModel):
    """Perceptual hashing (pHash) analysis and template comparison."""

    model_config = ConfigDict(populate_by_name=True)

    hash_hex: str = Field(..., description="64-bit hexadecimal perceptual hash")
    matched_reference_id: Optional[str] = Field(
        default=None, description="Closest matched template reference ID"
    )
    hamming_distance: Optional[int] = Field(
        default=None,
        description="Hamming distance to reference (0 = exact visual match)",
    )
    similarity_score: Optional[float] = Field(
        default=None,
        description="Normalized similarity score [0.0 - 1.0]",
    )
    is_match: Optional[bool] = Field(
        default=None,
        description="Whether distance is within configured template tolerance",
    )


class VisualReferenceImage(BaseModel):
    """Known-good document template registered for perceptual hash comparison."""

    model_config = ConfigDict(populate_by_name=True)

    reference_id: str = Field(..., description="Unique template reference identifier")
    template_name: str = Field(..., description="Human-readable template name")
    phash_hex: str = Field(..., description="Perceptual hash string of reference")
    description: Optional[str] = Field(
        default=None, description="Template description"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Template metadata"
    )


class VisualAnalysisResult(BaseModel):
    """Comprehensive visual forensic analysis result produced by Layer 4."""

    model_config = ConfigDict(populate_by_name=True)

    analysis_id: str = Field(
        default_factory=lambda: f"VIS-{uuid.uuid4().hex[:8].upper()}",
        description="Unique identifier for this visual analysis execution",
    )
    transaction_id: str = Field(
        ...,
        description="Correlated transaction identifier",
    )
    image_sha256: str = Field(
        ...,
        description="Cryptographic SHA-256 fingerprint of input image",
    )
    dimensions: Dict[str, int] = Field(
        ...,
        description="Image dimensions {'width': w, 'height': h, 'channels': c}",
    )
    file_size_bytes: int = Field(
        ...,
        description="Raw image byte size",
    )
    normal_ocr: OCRResult = Field(
        ...,
        description="Standard baseline OCR output",
    )
    enhanced_ocr: OCRResult = Field(
        ...,
        description="Enhanced pipeline OCR output",
    )
    hidden_text: HiddenTextResult = Field(
        ...,
        description="Hidden-text differential analysis",
    )
    ela: ELAResult = Field(
        ...,
        description="Error Level Analysis output",
    )
    phash: PHashResult = Field(
        ...,
        description="Perceptual hash and template similarity",
    )
    flags: List[VisualRiskFlag] = Field(
        default_factory=list,
        description="List of detected forensic evidence flags",
    )
    visual_evidence_status: VisualEvidenceStatus = Field(
        default=VisualEvidenceStatus.CLEAN,
        description="Aggregated visual risk classification (CLEAN, REVIEW, SUSPICIOUS)",
    )
    processing_time_ms: float = Field(
        default=0.0,
        description="Total visual analysis execution time in milliseconds",
    )
    provenance_id: Optional[str] = Field(
        default=None,
        description="Layer 3 ProvenanceRecord identifier",
    )
    lineage_node_ids: List[str] = Field(
        default_factory=list,
        description="Layer 3 LineageNode IDs generated for causal graph",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of visual inspection",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Model and environment diagnostics",
    )

    @property
    def status(self) -> VisualEvidenceStatus:
        """Backwards-compatible alias for visual_evidence_status."""
        return self.visual_evidence_status
