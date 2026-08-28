"""Tests for centralized configuration."""

import os
import pytest
from pydantic import ValidationError
from app.core.config import Settings, get_settings


def test_default_configuration():
    """Verify default configuration values."""
    settings = Settings()
    assert settings.app_name == "WARDEN"
    assert settings.app_version == "1.0.0"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.api_host == "0.0.0.0"
    assert settings.api_port == 8000
    assert settings.api_reload is False


def test_environment_variable_override(monkeypatch):
    """Verify that environment variables properly override defaults."""
    monkeypatch.setenv("APP_NAME", "WARDEN-CUSTOM")
    monkeypatch.setenv("APP_VERSION", "2.0.0-beta")
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("API_HOST", "127.0.0.1")
    monkeypatch.setenv("API_PORT", "9000")
    monkeypatch.setenv("API_RELOAD", "true")

    settings = Settings()
    assert settings.app_name == "WARDEN-CUSTOM"
    assert settings.app_version == "2.0.0-beta"
    assert settings.environment == "staging"
    assert settings.log_level == "DEBUG"
    assert settings.api_host == "127.0.0.1"
    assert settings.api_port == 9000
    assert settings.api_reload is True


def test_case_normalization(monkeypatch):
    """Verify normalization of lowercase/uppercase for log level and environment."""
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("ENVIRONMENT", "PRODUCTION")

    settings = Settings()
    assert settings.log_level == "DEBUG"
    assert settings.environment == "production"


def test_invalid_log_level(monkeypatch):
    """Verify validation error on unrecognized log level."""
    monkeypatch.setenv("LOG_LEVEL", "INVALID_LEVEL")
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_environment(monkeypatch):
    """Verify validation error on unrecognized environment."""
    monkeypatch.setenv("ENVIRONMENT", "invalid_env")
    with pytest.raises(ValidationError):
        Settings()


def test_cached_get_settings():
    """Verify get_settings() returns cached instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
