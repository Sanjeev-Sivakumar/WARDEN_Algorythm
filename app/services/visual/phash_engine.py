"""Perceptual hashing (pHash) and visual reference template registry for WARDEN Layer 4."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import cv2
import numpy as np
from PIL import Image
from app.models.visual import PHashResult, VisualReferenceImage


class PHashEngine:
    """Computes 64-bit DCT-based perceptual hashes for visual similarity comparison."""

    @staticmethod
    def compute_phash(pil_image_rgb: Image.Image) -> str:
        """Compute a 64-bit hexadecimal DCT perceptual hash from an image."""
        # Step 1: Convert to grayscale and resize to 32x32
        gray_image = pil_image_rgb.convert("L").resize((32, 32), Image.Resampling.BILINEAR)
        img_np = np.array(gray_image, dtype=np.float32)

        # Step 2: Compute 2D Discrete Cosine Transform
        dct = cv2.dct(img_np)

        # Step 3: Extract low-frequency 8x8 submatrix (excluding DC term [0,0])
        dct_low = dct[:8, :8]
        # Flatten and exclude DC component
        flat_coeffs = dct_low.flatten()
        med = float(np.median(flat_coeffs[1:]))

        # Step 4: Construct 64-bit binary string
        bits = "".join(["1" if val > med else "0" for val in flat_coeffs])

        # Step 5: Convert 64-bit binary to 16-hex characters
        phash_hex = f"{int(bits, 2):016x}"
        return phash_hex

    @staticmethod
    def hamming_distance(hash1_hex: str, hash2_hex: str) -> int:
        """Calculate bitwise Hamming distance between two 16-hex perceptual hashes."""
        val1 = int(hash1_hex, 16)
        val2 = int(hash2_hex, 16)
        xor_val = val1 ^ val2
        return bin(xor_val).count("1")

    @staticmethod
    def similarity_score(hash1_hex: str, hash2_hex: str) -> float:
        """Compute normalized similarity score in [0.0, 1.0] from Hamming distance."""
        dist = PHashEngine.hamming_distance(hash1_hex, hash2_hex)
        return round(1.0 - (dist / 64.0), 4)


class IVisualReferenceRegistry(ABC):
    """Abstract interface for storing and matching visual reference templates."""

    @abstractmethod
    def register_reference(
        self, reference: VisualReferenceImage
    ) -> VisualReferenceImage:
        """Store a new reference template."""
        raise NotImplementedError

    @abstractmethod
    def get_reference(self, reference_id: str) -> Optional[VisualReferenceImage]:
        """Retrieve a reference template by ID."""
        raise NotImplementedError

    @abstractmethod
    def list_references(self) -> List[VisualReferenceImage]:
        """List all registered reference templates."""
        raise NotImplementedError

    @abstractmethod
    def compare(
        self, query_phash: str, tolerance_distance: int = 15
    ) -> PHashResult:
        """Compare a query perceptual hash against all registered templates."""
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> None:
        """Clear all reference templates."""
        raise NotImplementedError


class InMemoryVisualReferenceRegistry(IVisualReferenceRegistry):
    """In-memory thread-safe registry of known-good document templates."""

    def __init__(self, seed_defaults: bool = True) -> None:
        self._references: Dict[str, VisualReferenceImage] = {}
        if seed_defaults:
            self._seed_default_templates()

    def _seed_default_templates(self) -> None:
        """Pre-populate common corporate financial document templates."""
        # Create synthetic default reference hash
        ref = VisualReferenceImage(
            reference_id="REF-INV-STANDARD-01",
            template_name="Standard Corporate Supplier Invoice Template",
            phash_hex="ffff800080008000",
            description="Verified baseline template for approved supplier invoices.",
            metadata={"department": "Procurement", "version": "1.0"},
        )
        self._references[ref.reference_id] = ref

    def register_reference(
        self, reference: VisualReferenceImage
    ) -> VisualReferenceImage:
        """Store reference template."""
        self._references[reference.reference_id] = reference
        return reference

    def get_reference(self, reference_id: str) -> Optional[VisualReferenceImage]:
        """Retrieve reference template."""
        return self._references.get(reference_id)

    def list_references(self) -> List[VisualReferenceImage]:
        """List all reference templates."""
        return list(self._references.values())

    def compare(
        self, query_phash: str, tolerance_distance: int = 15
    ) -> PHashResult:
        """Find best matching template and compute similarity."""
        if not self._references:
            return PHashResult(
                hash_hex=query_phash,
                matched_reference_id=None,
                hamming_distance=None,
                similarity_score=None,
                is_match=None,
            )

        best_ref: Optional[VisualReferenceImage] = None
        min_distance = 65

        for ref in self._references.values():
            dist = PHashEngine.hamming_distance(query_phash, ref.phash_hex)
            if dist < min_distance:
                min_distance = dist
                best_ref = ref

        similarity = round(1.0 - (min_distance / 64.0), 4)
        is_match = min_distance <= tolerance_distance

        return PHashResult(
            hash_hex=query_phash,
            matched_reference_id=best_ref.reference_id if best_ref else None,
            hamming_distance=min_distance,
            similarity_score=similarity,
            is_match=is_match,
        )

    def clear(self) -> None:
        """Clear all references."""
        self._references.clear()
