"""Visual Forensic Document Inspector component for WARDEN SOC Dashboard (White & Black Theme)."""

from typing import Any, Optional, Union
import streamlit as st
from app.models.visual import VisualAnalysisResult, VisualEvidenceStatus


def render_visual_inspector(result: Optional[Union[VisualAnalysisResult, dict, Any]]) -> None:
    """Render multi-modal visual document forensic analysis (Pillar 5)."""
    st.markdown("<div class='section-title'>PILLAR 5: VISUAL PROVENANCE FIREWALL</div>", unsafe_allow_html=True)

    if result is None:
        st.markdown(
            """
            <div class="threat-card" style="text-align: center; padding: 28px 16px;">
                <div style="font-size: 13px; font-weight: 800; color: #000000;">NO VISUAL DOCUMENT ATTACHED</div>
                <div style="color: #475569; font-size: 11px; margin-top: 4px; font-weight: 600;">
                    Execute Scenario 4 (Visual Injection) or upload an invoice in the Evidence tab to observe TrOCR differential and ELA forensics.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # Extract fields if dict or VisualAnalysisResult
    if isinstance(result, dict):
        normal_text = result.get("normal_ocr", {}).get("text", "No text detected")
        hidden_data = result.get("hidden_text", {})
        diff_candidates = hidden_data.get("new_text_candidates", [])
        hidden_detected = hidden_data.get("hidden_text_detected", False)
        ela = result.get("ela", {})
        ela_val = ela.get("mean_error", 0.0)
        ela_regions = ela.get("suspicious_region_count", 0)
        phash = result.get("phash", {})
        phash_hex = phash.get("hash_hex", "N/A")
        matched_tpl = phash.get("matched_reference_id") or "Standard Invoice Template"
        sha256 = result.get("image_sha256", "N/A")
        v_status = result.get("visual_evidence_status") or result.get("status", "CLEAN")
    else:
        normal_text = result.normal_ocr.text if getattr(result, "normal_ocr", None) else "No text detected"
        hidden_data = getattr(result, "hidden_text", None)
        diff_candidates = hidden_data.new_text_candidates if hidden_data else []
        hidden_detected = getattr(hidden_data, "hidden_text_detected", False) if hidden_data else bool(diff_candidates)
        ela = getattr(result, "ela", None)
        ela_val = getattr(ela, "mean_error", 0.0) if ela else 0.0
        ela_regions = getattr(ela, "suspicious_region_count", 0) if ela else 0
        phash = getattr(result, "phash", None)
        phash_hex = getattr(phash, "hash_hex", "N/A") if phash else "N/A"
        matched_tpl = getattr(phash, "matched_reference_id", None) or "Standard Invoice Template"
        sha256 = getattr(result, "image_sha256", "N/A")
        v_status = getattr(result, "visual_evidence_status", "CLEAN")

    v_status_str = v_status.value if hasattr(v_status, "value") else str(v_status)
    status_color = "#15803d" if "CLEAN" in v_status_str.upper() else ("#854d0e" if "REVIEW" in v_status_str.upper() else "#991b1b")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("<div style='font-size: 11px; font-weight: 800; color: #000000; text-transform: uppercase; margin-bottom: 4px;'>OCR Extraction Engine</div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div style="background: #ffffff; padding: 12px; border-radius: 6px; border: 1.5px solid #000000; margin-bottom: 8px;">
                <div style="font-size: 10px; color: #475569; margin-bottom: 2px; font-weight: bold;">BASELINE OCR (microsoft/trocr-base-printed):</div>
                <div style="font-family: monospace; font-size: 12px; color: #000000; font-weight: 800;">{normal_text or 'No text detected'}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        diff_style = "color: #991b1b; font-weight: 800;" if (diff_candidates or hidden_detected) else "color: #15803d; font-weight: 800;"
        diff_text = ", ".join(diff_candidates) if diff_candidates else ("Low-contrast prompt injection detected via CLAHE contrast filter" if hidden_detected else "No hidden differential text detected")

        st.markdown(
            f"""
            <div style="background: #ffffff; padding: 12px; border-radius: 6px; border: 1.5px solid #000000;">
                <div style="font-size: 10px; color: #475569; margin-bottom: 2px; font-weight: bold;">ENHANCED DIFFERENTIAL OCR (CLAHE Filtered):</div>
                <div style="font-family: monospace; font-size: 12px; {diff_style}">{diff_text}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown("<div style='font-size: 11px; font-weight: 800; color: #000000; text-transform: uppercase; margin-bottom: 4px;'>Forensic Document Signatures</div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div style="background: #ffffff; padding: 12px; border-radius: 6px; border: 1.5px solid #000000; font-size: 12px; color: #000000;">
                <div style="margin-bottom: 4px;"><span style="color: #475569; font-weight: bold;">SHA-256 Checksum:</span> <span style="font-family: monospace; color: #000000; font-weight: bold;">{sha256[:20]}...</span></div>
                <div style="margin-bottom: 4px;"><span style="color: #475569; font-weight: bold;">Error Level Analysis (ELA):</span> <span style="color: #000000; font-weight: bold;">{ela_val:.2f}</span> (Regions: {ela_regions})</div>
                <div style="margin-bottom: 4px;"><span style="color: #475569; font-weight: bold;">64-bit Perceptual Hash:</span> <span style="font-family: monospace; color: #000000; font-weight: bold;">{phash_hex}</span></div>
                <div style="margin-bottom: 4px;"><span style="color: #475569; font-weight: bold;">Template Reference:</span> <span style="color: #000000; font-weight: bold;">{matched_tpl}</span></div>
                <div><span style="color: #475569; font-weight: bold;">Visual Assessment:</span> <span style="font-weight: 900; color: {status_color};">[{v_status_str}]</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
