"""Transformer-based OCR Engine with TrOCR line-level recognition for WARDEN Layer 4."""

import time
from typing import List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image
from app.core.logging import get_logger
from app.models.visual import OCRResult, TextRegion

logger = get_logger("ocr_engine")

MODEL_NAME = "microsoft/trocr-base-printed"

# Global cached singletons for lazy model loading
_trocr_processor = None
_trocr_model = None
_model_load_failed = False


def get_trocr_components() -> Tuple[Optional[object], Optional[object]]:
    """Lazy load and cache TrOCR processor and model once per process."""
    global _trocr_processor, _trocr_model, _model_load_failed

    if _trocr_processor is not None and _trocr_model is not None:
        return _trocr_processor, _trocr_model

    if _model_load_failed:
        return None, None

    try:
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        import torch

        logger.info("Loading TrOCR model '%s' (this happens once)...", MODEL_NAME)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _trocr_processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
        _trocr_model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME).to(device)
        _trocr_model.eval()
        logger.info("TrOCR model successfully loaded on %s.", device)
        return _trocr_processor, _trocr_model
    except Exception as exc:
        logger.warning(
            "TrOCR model initialization deferred or fallback active: %s", str(exc)
        )
        _model_load_failed = True
        return None, None


class OCREngine:
    """Multi-line document text recognition engine using OpenCV line segmentation and TrOCR."""

    def __init__(self, force_fallback: bool = False) -> None:
        self.force_fallback = force_fallback

    @staticmethod
    def segment_text_lines(np_image_rgb: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect horizontal text line bounding boxes [x, y, w, h] using OpenCV morphological operations."""
        gray = cv2.cvtColor(np_image_rgb, cv2.COLOR_RGB2GRAY)
        # Binarize with Otsu
        _, thresh = cv2.threshold(
            gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
        )

        # Morphological horizontal kernel to merge characters into text lines
        kernel_width = max(15, int(np_image_rgb.shape[1] * 0.05))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_width, 3))
        dilated = cv2.dilate(thresh, kernel, iterations=2)

        # Find contours
        contours, _ = cv2.findContours(
            dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        boxes = []
        min_h = 8
        min_w = 20
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if w >= min_w and h >= min_h:
                # Add slight padding
                pad_x = 4
                pad_y = 2
                x_pad = max(0, x - pad_x)
                y_pad = max(0, y - pad_y)
                w_pad = min(np_image_rgb.shape[1] - x_pad, w + 2 * pad_x)
                h_pad = min(np_image_rgb.shape[0] - y_pad, h + 2 * pad_y)
                boxes.append((x_pad, y_pad, w_pad, h_pad))

        # Sort boxes top-to-bottom (by y coordinate)
        boxes.sort(key=lambda b: (b[1] // 15, b[0]))
        return boxes

    def recognize_line_trocr(
        self, line_crop: Image.Image, processor: object, model: object
    ) -> str:
        """Run Hugging Face TrOCR inference on a single text line crop."""
        try:
            import torch

            device = next(model.parameters()).device
            pixel_values = processor(
                line_crop.convert("RGB"), return_tensors="pt"
            ).pixel_values.to(device)
            with torch.no_grad():
                generated_ids = model.generate(pixel_values, max_new_tokens=64)
            generated_text = processor.batch_decode(
                generated_ids, skip_special_tokens=True
            )[0]
            return generated_text.strip()
        except Exception as exc:
            logger.debug("TrOCR line inference error: %s", str(exc))
            return ""

    def process_image(
        self,
        pil_image: Image.Image,
        pipeline_name: str = "NORMAL",
    ) -> OCRResult:
        """Perform document OCR via line segmentation and TrOCR recognition."""
        start_time = time.perf_counter()
        np_image = np.array(pil_image.convert("RGB"))
        boxes = self.segment_text_lines(np_image)

        processor, model = (None, None) if self.force_fallback else get_trocr_components()
        recognized_regions: List[TextRegion] = []
        recognized_lines: List[str] = []

        if processor is not None and model is not None and len(boxes) > 0:
            for bbox in boxes:
                x, y, w, h = bbox
                crop = pil_image.crop((x, y, x + w, y + h))
                text = self.recognize_line_trocr(crop, processor, model)
                if text:
                    recognized_lines.append(text)
                    recognized_regions.append(
                        TextRegion(
                            bbox=[x, y, w, h],
                            text=text,
                            confidence=None,  # Not fabricated
                            source=f"TrOCR_{pipeline_name}",
                        )
                    )
        elif len(boxes) > 0:
            # Morphological fallback if neural weights unavailable
            for i, bbox in enumerate(boxes):
                x, y, w, h = bbox
                fallback_line = f"[Text Line {i+1} at y={y}]"
                recognized_regions.append(
                    TextRegion(
                        bbox=[x, y, w, h],
                        text=fallback_line,
                        confidence=None,
                        source=f"FALLBACK_{pipeline_name}",
                    )
                )

        full_text = "\n".join(recognized_lines) if recognized_lines else ""
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return OCRResult(
            text=full_text,
            confidence=None,  # No fabricated confidence
            model_name=MODEL_NAME,
            processing_time_ms=round(elapsed_ms, 2),
            regions=recognized_regions,
            pipeline=pipeline_name,
        )
