"""Tests for custom exception hierarchy."""

import pytest
from app.core.exceptions import (
    ConfigurationError,
    LayerDisabledError,
    LayerError,
    LayerExecutionError,
    LayerNotFoundError,
    SecurityError,
    WardenError,
    WardenValidationError,
)


def test_warden_error_base():
    """Verify base WardenError string representation."""
    err = WardenError("General failure", details={"code": 500})
    assert str(err) == "General failure (Details: {'code': 500})"
    assert err.message == "General failure"
    assert err.details == {"code": 500}

    err_no_details = WardenError("Simple failure")
    assert str(err_no_details) == "Simple failure"


def test_layer_error_hierarchy():
    """Verify LayerError formats layer_name prefix properly."""
    layer_err = LayerError("Execution failed", layer_name="IntentDNA", details={"step": 2})
    assert str(layer_err) == "[IntentDNA] Execution failed (Details: {'step': 2})"

    assert issubclass(LayerExecutionError, LayerError)
    assert issubclass(LayerNotFoundError, LayerError)
    assert issubclass(LayerDisabledError, LayerError)
    assert issubclass(LayerError, WardenError)


def test_specific_exceptions():
    """Verify specific exception classes inherit from WardenError."""
    assert issubclass(ConfigurationError, WardenError)
    assert issubclass(WardenValidationError, WardenError)
    assert issubclass(SecurityError, WardenError)


def test_raising_and_catching_custom_exceptions():
    """Verify catching custom exceptions using base class."""
    with pytest.raises(WardenError) as exc_info:
        raise SecurityError("Unauthorized bypass attempted")

    assert isinstance(exc_info.value, SecurityError)
    assert "Unauthorized bypass attempted" in str(exc_info.value)
