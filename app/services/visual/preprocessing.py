"""Image preprocessing and enhancement pipelines for WARDEN Layer 4."""

from enum import Enum
from typing import Dict
import cv2
import numpy as np
from PIL import Image


class PreprocessingPipeline(str, Enum):
    """Supported image enhancement pipelines."""

    NORMAL = "NORMAL"
    CONTRAST_ENHANCED = "CONTRAST_ENHANCED"
    GAMMA_ENHANCED = "GAMMA_ENHANCED"
    ADAPTIVE_THRESHOLD = "ADAPTIVE_THRESHOLD"


class ImagePreprocessor:
    """Applies controlled computer vision filters to expose hidden or low-contrast text."""

    @staticmethod
    def apply_pipeline(
        np_image_rgb: np.ndarray, pipeline: PreprocessingPipeline
    ) -> np.ndarray:
        """Apply a specific enhancement transformation to an RGB numpy image."""
        if pipeline == PreprocessingPipeline.NORMAL:
            return np_image_rgb.copy()

        if pipeline == PreprocessingPipeline.CONTRAST_ENHANCED:
            return ImagePreprocessor.enhance_contrast_clahe(np_image_rgb)

        if pipeline == PreprocessingPipeline.GAMMA_ENHANCED:
            return ImagePreprocessor.enhance_gamma(np_image_rgb, gamma=0.4)

        if pipeline == PreprocessingPipeline.ADAPTIVE_THRESHOLD:
            return ImagePreprocessor.apply_adaptive_threshold(np_image_rgb)

        return np_image_rgb.copy()

    @staticmethod
    def enhance_contrast_clahe(np_image_rgb: np.ndarray) -> np.ndarray:
        """Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) in LAB color space."""
        lab = cv2.cvtColor(np_image_rgb, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        limg = cv2.merge((cl, a, b))
        return cv2.cvtColor(limg, cv2.COLOR_LAB2RGB)

    @staticmethod
    def enhance_gamma(np_image_rgb: np.ndarray, gamma: float = 0.4) -> np.ndarray:
        """Apply non-linear gamma correction to amplify faint/subtle contrast differences."""
        inv_gamma = 1.0 / gamma
        table = np.array(
            [((i / 255.0) ** inv_gamma) * 255 for i in np.arange(0, 256)]
        ).astype("uint8")
        return cv2.LUT(np_image_rgb, table)

    @staticmethod
    def apply_adaptive_threshold(np_image_rgb: np.ndarray) -> np.ndarray:
        """Apply adaptive Gaussian thresholding to separate low-contrast foreground from background."""
        gray = cv2.cvtColor(np_image_rgb, cv2.COLOR_RGB2GRAY)
        # Apply slight blur to reduce high frequency noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        thresh = cv2.adaptiveThreshold(
            blurred,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            15,
            4,
        )
        return cv2.cvtColor(thresh, cv2.COLOR_GRAY2RGB)

    @staticmethod
    def generate_all_variants(np_image_rgb: np.ndarray) -> Dict[str, Image.Image]:
        """Generate PIL images for all enhancement pipelines."""
        variants: Dict[str, Image.Image] = {}
        for pipe in PreprocessingPipeline:
            processed_np = ImagePreprocessor.apply_pipeline(np_image_rgb, pipe)
            variants[pipe.value] = Image.fromarray(processed_np)
        return variants
