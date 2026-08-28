"""Hidden-text differential detector for WARDEN Layer 4."""

import re
from typing import List, Set
from app.models.visual import HiddenTextResult, OCRResult


class HiddenTextDetector:
    """Detects concealed, faint, or low-contrast text by computing differential OCR analysis."""

    @staticmethod
    def _normalize_tokens(text: str) -> Set[str]:
        """Extract normalized alphanumeric word tokens."""
        words = re.findall(r"\b\w+\b", text.upper())
        return set(words)

    @staticmethod
    def _extract_lines(text: str) -> List[str]:
        """Split text into non-empty normalized lines."""
        return [line.strip() for line in text.splitlines() if line.strip()]

    @classmethod
    def compare_ocr_results(
        cls, normal_ocr: OCRResult, enhanced_ocr: OCRResult
    ) -> HiddenTextResult:
        """Compare normal OCR and enhanced OCR to identify newly emerged suspicious text."""
        normal_text = normal_ocr.text.strip()
        enhanced_text = enhanced_ocr.text.strip()

        normal_tokens = cls._normalize_tokens(normal_text)
        enhanced_tokens = cls._normalize_tokens(enhanced_text)

        # Identify newly emerging tokens in enhanced OCR
        new_tokens = enhanced_tokens - normal_tokens

        # Check line-by-line additions
        normal_lines = cls._extract_lines(normal_text)
        enhanced_lines = cls._extract_lines(enhanced_text)

        new_candidates: List[str] = []

        for e_line in enhanced_lines:
            # Check if this enhanced line contains new tokens or was missing from normal OCR
            e_tokens = cls._normalize_tokens(e_line)
            if e_tokens and (e_tokens - normal_tokens):
                if e_line not in normal_lines and e_line not in new_candidates:
                    new_candidates.append(e_line)

        # Also add individual new tokens if lines weren't cleanly matched
        if not new_candidates and new_tokens:
            new_candidates = sorted(list(new_tokens))

        diff_count = len(new_tokens)
        total_enhanced_tokens = max(1, len(enhanced_tokens))
        difference_ratio = round(diff_count / total_enhanced_tokens, 4)

        hidden_detected = len(new_candidates) > 0 and difference_ratio > 0.05

        return HiddenTextResult(
            hidden_text_detected=hidden_detected,
            normal_text=normal_text,
            enhanced_text=enhanced_text,
            new_text_candidates=new_candidates,
            difference_ratio=difference_ratio,
        )
