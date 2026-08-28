"""API integration tests for Layer 4: Visual Provenance Firewall endpoints."""

import io
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
import pytest
from app.main import app


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


@pytest.fixture
def clean_png_bytes() -> bytes:
    """Generate a clean invoice in memory."""
    img = Image.new("RGB", (300, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "INVOICE #999", fill=(0, 0, 0))
    draw.text((20, 60), "Amount: USD 1500", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_api_visual_analyze_success(client, clean_png_bytes):
    """API Test 1: Upload and analyze image via multipart/form-data."""
    files = {
        "file": ("invoice.png", clean_png_bytes, "image/png"),
    }
    data = {
        "transaction_id": "TX-API-VIS-100",
        "agent_id": "PROCUREMENT-001",
    }

    response = client.post("/visual/analyze", files=files, data=data)
    assert response.status_code == 200

    body = response.json()
    assert body["analysis_id"].startswith("VIS-")
    assert body["transaction_id"] == "TX-API-VIS-100"
    assert len(body["image_sha256"]) == 64
    assert body["dimensions"]["width"] == 300
    assert body["dimensions"]["height"] == 200
    assert body["visual_evidence_status"] in ["CLEAN", "REVIEW", "SUSPICIOUS"]


def test_api_visual_analyze_corrupted_file(client):
    """API Test 2: Uploading corrupted non-image file returns 422."""
    files = {
        "file": ("corrupted.png", b"CORRUPTED_NON_IMAGE_DATA", "image/png"),
    }
    data = {
        "transaction_id": "TX-BAD-IMG",
    }

    response = client.post("/visual/analyze", files=files, data=data)
    assert response.status_code == 422
    assert "Malformed or corrupted image" in response.json()["detail"]


def test_api_visual_references_register_and_list(client):
    """API Test 3: Register and list reference templates."""
    ref_payload = {
        "reference_id": "REF-API-TEMPLATE-01",
        "template_name": "API Test Supplier Template",
        "phash_hex": "1234567890abcdef",
        "description": "Registered via API test",
    }

    post_res = client.post("/visual/references", json=ref_payload)
    assert post_res.status_code == 201
    assert post_res.json()["reference_id"] == "REF-API-TEMPLATE-01"

    get_res = client.get("/visual/references")
    assert get_res.status_code == 200
    refs = get_res.json()
    assert any(r["reference_id"] == "REF-API-TEMPLATE-01" for r in refs)
