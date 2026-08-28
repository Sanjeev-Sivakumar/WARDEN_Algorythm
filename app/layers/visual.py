"""Layer 4: Visual Provenance Firewall Layer implementation conforming to BaseLayer."""

from typing import Optional, Union
from app.interfaces.layer import BaseLayer, LayerInput
from app.models.events import WardenEvent, WardenLayer
from app.services.provenance_service import ProvenanceLineageService
from app.services.visual.ocr_engine import OCREngine
from app.services.visual.phash_engine import IVisualReferenceRegistry
from app.services.visual.visual_service import VisualFirewallService


class VisualFirewallLayer(BaseLayer):
    """Layer 4: Visual Forensic Inspection and Multi-Modal Provenance Firewall."""

    def __init__(
        self,
        reference_registry: Optional[IVisualReferenceRegistry] = None,
        provenance_service: Optional[ProvenanceLineageService] = None,
        ocr_engine: Optional[OCREngine] = None,
        is_enabled: bool = True,
    ) -> None:
        super().__init__(
            layer_id="layer_4_visual_firewall",
            layer_name="Visual Provenance Firewall Layer",
            layer_level=WardenLayer.LAYER_4_VISUAL_FIREWALL,
            is_enabled=is_enabled,
        )
        self.service = VisualFirewallService(
            reference_registry=reference_registry,
            provenance_service=provenance_service,
            ocr_engine=ocr_engine,
        )

    def process(self, input_data: LayerInput) -> WardenEvent:
        """Process visual input artifact, perform forensic inspection, and emit WARDEN event."""
        self.validate_input(input_data)

        image_data: Union[bytes, str] = (
            input_data.data.get("image_bytes")
            or input_data.data.get("image_path")
            or input_data.data.get("image")
        )

        result, event = self.service.analyze_image(
            image_input=image_data,
            transaction_id=input_data.transaction_id,
            agent_id=input_data.agent_id,
            metadata=input_data.metadata,
        )

        return event
