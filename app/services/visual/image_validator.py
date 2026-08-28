"""Image ingestion and validation service for WARDEN Layer 4."""

import base64
import hashlib
import io
import os
from typing import Tuple, Union
import numpy as np
from PIL import Image, ImageOps
from app.core.exceptions import WardenValidationError

SUPPORTED_FORMATS = {"PNG", "JPEG", "JPG", "WEBP", "MPO"}
MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_DIMENSION = 8192
MIN_DIMENSION = 10


class ImageValidator:
    """Validates raw visual payloads and extracts cryptographic fingerprints."""

    @staticmethod
    def validate_and_load(
        image_input: Union[bytes, str, io.BytesIO]
    ) -> Tuple[Image.Image, np.ndarray, str, int]:
        """Validate input image bytes or file path.

        Returns:
            Tuple of (PIL.Image in RGB, numpy ndarray in RGB, SHA-256 hex string, byte length)
        """
        raw_bytes: bytes

        if isinstance(image_input, str):
            if os.path.exists(image_input):
                file_size = os.path.getsize(image_input)
                if file_size == 0:
                    raise WardenValidationError("Image file is empty (0 bytes).")
                if file_size > MAX_FILE_SIZE_BYTES:
                    raise WardenValidationError(
                        f"Image file exceeds maximum permitted size of {MAX_FILE_SIZE_BYTES // (1024*1024)}MB."
                    )
                with open(image_input, "rb") as f:
                    raw_bytes = f.read()
            else:
                try:
                    clean_b64 = image_input
                    if "," in clean_b64 and "base64" in clean_b64[:40]:
                        clean_b64 = clean_b64.split(",", 1)[1]
                    raw_bytes = base64.b64decode(clean_b64)
                except Exception:
                    raise WardenValidationError(
                        f"Image file '{image_input[:60]}' not found on filesystem and could not be decoded as base64."
                    )
        elif isinstance(image_input, io.BytesIO):
            raw_bytes = image_input.getvalue()
        elif isinstance(image_input, bytes):
            raw_bytes = image_input
        else:
            raise WardenValidationError(
                f"Unsupported image input type: {type(image_input)}"
            )

        # Invariant 1: Byte length check
        byte_length = len(raw_bytes)
        if byte_length == 0:
            raise WardenValidationError("Received empty image byte payload.")
        if byte_length > MAX_FILE_SIZE_BYTES:
            raise WardenValidationError(
                f"Image payload size ({byte_length} bytes) exceeds limit ({MAX_FILE_SIZE_BYTES} bytes)."
            )

        # Invariant 2: Cryptographic SHA-256 fingerprint
        image_sha256 = hashlib.sha256(raw_bytes).hexdigest()

        # Invariant 3: Pillow decoding and header verification
        try:
            pil_image = Image.open(io.BytesIO(raw_bytes))
            pil_image.verify()  # Verifies file integrity
            # Reload because verify() closes the stream / leaves image unusable
            pil_image = Image.open(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise WardenValidationError(
                f"Malformed or corrupted image payload: {str(exc)}"
            )

        image_format = (pil_image.format or "UNKNOWN").upper()
        if image_format not in SUPPORTED_FORMATS:
            raise WardenValidationError(
                f"Unsupported image format '{image_format}'. Supported formats: {sorted(list(SUPPORTED_FORMATS))}"
            )

        # Invariant 4: Non-zero and reasonable dimensions
        width, height = pil_image.size
        if width < MIN_DIMENSION or height < MIN_DIMENSION:
            raise WardenValidationError(
                f"Image dimensions ({width}x{height}) are too small (minimum {MIN_DIMENSION}x{MIN_DIMENSION})."
            )
        if width > MAX_DIMENSION or height > MAX_DIMENSION:
            raise WardenValidationError(
                f"Image dimensions ({width}x{height}) exceed maximum allowed dimension ({MAX_DIMENSION}px)."
            )

        # Invariant 5: Convert to standard RGB
        try:
            # Handle orientation EXIF tags if present
            pil_image = ImageOps.exif_transpose(pil_image)
            if pil_image.mode != "RGB":
                rgb_image = pil_image.convert("RGB")
            else:
                rgb_image = pil_image

            np_image = np.array(rgb_image)
        except Exception as exc:
            raise WardenValidationError(
                f"Failed to normalize image color channels to RGB: {str(exc)}"
            )

        return rgb_image, np_image, image_sha256, byte_length
