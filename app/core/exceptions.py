"""Centralized exception hierarchy for WARDEN."""

from typing import Any, Optional


class WardenError(Exception):
    """Base exception for all WARDEN-related errors."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} (Details: {self.details})"
        return self.message


class ConfigurationError(WardenError):
    """Raised when configuration is invalid or missing."""


class WardenValidationError(WardenError):
    """Raised when data fails domain validation within WARDEN."""


class LayerError(WardenError):
    """Base exception for layer processing errors."""

    def __init__(
        self,
        message: str,
        layer_name: Optional[str] = None,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message, details)
        self.layer_name = layer_name

    def __str__(self) -> str:
        layer_prefix = f"[{self.layer_name}] " if self.layer_name else ""
        if self.details:
            return f"{layer_prefix}{self.message} (Details: {self.details})"
        return f"{layer_prefix}{self.message}"


class LayerExecutionError(LayerError):
    """Raised when a layer encounters an unexpected error during execution."""


class LayerNotFoundError(LayerError):
    """Raised when a requested layer is not registered or found."""


class LayerDisabledError(LayerError):
    """Raised when attempting to execute a disabled layer."""


class SecurityError(WardenError):
    """Raised when an explicit security invariant is violated."""
