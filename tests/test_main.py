"""Tests for application factory and startup components."""

from fastapi.testclient import TestClient
from app.core.config import Settings
from app.core.logging import get_logger, setup_logging
from app.main import create_app, print_startup_banner


def test_startup_banner_output():
    """Verify startup banner format and contents."""
    custom_settings = Settings(
        app_name="WARDEN",
        app_version="1.0.0",
        environment="development",
    )
    banner = print_startup_banner(custom_settings)
    assert "WARDEN v1.0.0" in banner
    assert "Runtime Governance Layer" in banner
    assert "Environment: development" in banner
    assert "Status: READY" in banner


def test_create_app_factory():
    """Verify application factory initializes with correct metadata."""
    custom_settings = Settings(
        app_name="WARDEN-TEST",
        app_version="1.2.3",
        environment="test",
    )
    test_app = create_app(custom_settings)
    assert test_app.title == "WARDEN-TEST"
    assert test_app.version == "1.2.3"


def test_logging_setup():
    """Verify setup_logging configures logger properly."""
    setup_logging("DEBUG")
    logger = get_logger("test_module")
    assert logger.name == "warden.test_module"
