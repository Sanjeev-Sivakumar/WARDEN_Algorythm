"""Test Suite for WARDEN Evidence Ingress & Storage Subsystem."""

import os
import shutil
import tempfile
import pytest
from app.services.evidence_store import EvidenceRecord, EvidenceStore


@pytest.fixture
def temp_evidence_dir():
    """Create a temporary directory for evidence storage tests."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


class TestEvidenceStore:
    def test_store_evidence_png(self, temp_evidence_dir):
        store = EvidenceStore(base_dir=temp_evidence_dir)
        dummy_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"

        rec = store.store_evidence(
            transaction_id="TX-TEST-0001",
            filename="invoice.png",
            file_bytes=dummy_png,
            agent_id="PROCUREMENT-001",
            intent_id="INTENT-001",
            metadata={"amount": 5000.0},
        )

        assert rec.transaction_id == "TX-TEST-0001"
        assert rec.filename == "invoice.png"
        assert rec.file_type == "PNG"
        assert len(rec.sha256) == 64
        assert os.path.exists(rec.original_path)
        assert os.path.exists(os.path.join(rec.derived_dir, "metadata.json"))

    def test_save_and_retrieve_derived_artifacts(self, temp_evidence_dir):
        store = EvidenceStore(base_dir=temp_evidence_dir)
        store.store_evidence(
            transaction_id="TX-TEST-0002",
            filename="receipt.jpg",
            file_bytes=b"dummy-jpg-bytes",
        )

        store.save_derived_artifacts(
            transaction_id="TX-TEST-0002",
            ocr_text="INVOICE #INV-1001\nTOTAL: 5000",
            enhanced_image_bytes=b"enhanced-png-bytes",
            forensic_summary={"status": "CLEAN", "ela_error": 1.2},
        )

        rec = store.get_evidence("TX-TEST-0002")
        assert rec is not None
        assert rec.filename == "receipt.jpg"

        derived_ocr = os.path.join(rec.derived_dir, "ocr.txt")
        assert os.path.exists(derived_ocr)
        with open(derived_ocr, "r") as f:
            assert "INV-1001" in f.read()

    def test_extract_image_bytes_formats(self):
        # PNG
        png_bytes = b"sample-png"
        out_bytes, out_text = EvidenceStore.extract_image_bytes_from_document("doc.png", png_bytes)
        assert out_bytes == png_bytes

        # TXT
        txt_bytes = b"Invoice #123\nAmount: 5000"
        out_bytes, out_text = EvidenceStore.extract_image_bytes_from_document("doc.txt", txt_bytes)
        assert out_bytes is not None
        assert "Invoice #123" in out_text

        # PDF
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Title (Invoice) >>\nendobj"
        out_bytes, out_text = EvidenceStore.extract_image_bytes_from_document("doc.pdf", pdf_bytes)
        assert out_bytes is not None
