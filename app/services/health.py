"""Health and status service for WARDEN."""

from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field
from app.core.config import get_settings


class HealthResponse(BaseModel):
    """Structured response model for system health checks."""

    model_config = ConfigDict(
        populate_by_name=True,
    )

    service: str = Field(
        default="WARDEN",
        description="Name of the service",
    )
    status: str = Field(
        default="healthy",
        description="Health status indicator",
    )
    version: str = Field(
        ...,
        description="Current application version",
    )
    environment: str = Field(
        ...,
        description="Runtime environment name",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the health check",
    )


class HealthService:
    """Service responsible for evaluating core system health and status."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def get_health(self) -> HealthResponse:
        """Generate structured health status."""
        return HealthResponse(
            service=self.settings.app_name,
            status="healthy",
            version=self.settings.app_version,
            environment=self.settings.environment,
            timestamp=datetime.now(timezone.utc),
        )
