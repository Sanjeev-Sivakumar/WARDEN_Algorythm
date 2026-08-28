"""Tests for health check service and endpoints."""

from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.services.health import HealthResponse, HealthService


@pytest.fixture
def client():
    """Create test client for API testing."""
    return TestClient(app)


def test_health_service_direct():
    """Verify HealthService business logic."""
    service = HealthService()
    health = service.get_health()

    assert isinstance(health, HealthResponse)
    assert health.service == "WARDEN"
    assert health.status == "healthy"
    assert health.version == "1.0.0"
    assert health.environment in ["development", "staging", "production", "test"]
    assert health.timestamp is not None


def test_health_endpoint(client):
    """Verify GET /health HTTP endpoint."""
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["service"] == "WARDEN"
    assert data["status"] == "healthy"
    assert data["version"] == "1.0.0"
    assert "environment" in data
    assert "timestamp" in data
    # Ensure no sensitive config keys are leaked
    assert "secret" not in data
    assert "password" not in data
    assert "key" not in data


def test_root_endpoint(client):
    """Verify GET / root endpoint."""
    response = client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert data["service"] == "WARDEN"
    assert data["status"] == "READY"
