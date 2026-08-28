"""Error Level Analysis (ELA) forensic detection for WARDEN Layer 4."""

import io
from typing import Tuple
import cv2
import numpy as np
from PIL import Image, ImageChops, ImageEnhance
from app.models.visual import ELAResult


class ELADetector:
    """Computes compression artifacts and error level variance to detect image tampering/splicing."""

    DEFAULT_QUALITY = 90
    AMPLIFICATION_SCALE = 20.0
    HIGH_ERROR_THRESHOLD = 35.0  # Pixel difference intensity threshold for anomaly

    @classmethod
    def compute_ela(
        cls,
        pil_image_rgb: Image.Image,
        quality: int = DEFAULT_QUALITY,
    ) -> Tuple[ELAResult, Image.Image]:
        """Perform Error Level Analysis by resaving as JPEG and amplifying compression differences."""
        # Step 1: Save image as JPEG at specified quality in-memory
        buffer = io.BytesIO()
        pil_image_rgb.save(buffer, "JPEG", quality=quality)
        buffer.seek(0)
        recompressed = Image.open(buffer)

        # Step 2: Calculate pixel-wise absolute difference
        diff = ImageChops.difference(pil_image_rgb, recompressed)

        # Step 3: Compute raw difference statistics
        diff_np = np.array(diff).astype(np.float32)
        mean_error = float(np.mean(diff_np))
        max_error = float(np.max(diff_np))

        # Step 4: Amplify difference map for visualization/segmentation
        extrema = diff.getextrema()
        max_diff = max([ex[1] for ex in extrema]) if extrema else 1
        scale = 255.0 / max(1, max_diff)
        amplified = ImageEnhance.Brightness(diff).enhance(scale)

        # Step 5: Detect localized high-error anomalous clusters
        amplified_np = np.array(amplified)
        if len(amplified_np.shape) == 3:
            gray_diff = cv2.cvtColor(amplified_np, cv2.COLOR_RGB2GRAY)
        else:
            gray_diff = amplified_np

        # Threshold to identify hot spots
        _, thresh = cv2.threshold(
            gray_diff, 80, 255, cv2.THRESH_BINARY
        )
        contours, _ = cv2.findContours(
            thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        # Count significant anomalous clusters (e.g. > 100 pixels)
        suspicious_regions = 0
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > 100:
                suspicious_regions += 1

        result = ELAResult(
            ela_available=True,
            mean_error=round(mean_error, 2),
            max_error=round(max_error, 2),
            suspicious_region_count=suspicious_regions,
            quality_level=quality,
            details={
                "max_raw_diff": int(max_diff),
                "amplification_scale": round(scale, 2),
                "total_contours": len(contours),
            },
        )

        return result, amplified
