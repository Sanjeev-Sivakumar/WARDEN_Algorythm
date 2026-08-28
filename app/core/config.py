"""Centralized configuration management for WARDEN."""

from functools import lru_cache
from typing import Literal
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings loaded from environment and .env files."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application Identity
    app_name: str = Field(
        default="WARDEN",
        description="Name of the application",
    )
    app_version: str = Field(
        default="1.0.0",
        description="Application semantic version",
    )
    environment: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        description="Current runtime environment",
    )

    # Logging Configuration
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Standard log level threshold",
    )

    # Server Configuration
    api_host: str = Field(
        default="0.0.0.0",
        description="Binding host for the API server",
    )
    api_port: int = Field(
        default=8000,
        description="Binding port for the API server",
    )
    api_reload: bool = Field(
        default=False,
        description="Enable automatic reload on code changes (dev only)",
    )

    # LLM Judge Configuration (Pillar 7)
    groq_api_key: str | None = Field(
        default=None,
        description="API key for Groq LLM inference",
    )
    judge_model: str = Field(
        default="openai/gpt-oss-120b",
        description="LLM model identifier used for contextual security evaluation",
    )
    judge_timeout_seconds: float = Field(
        default=15.0,
        description="Timeout limit in seconds for LLM Judge requests",
    )
    judge_max_retries: int = Field(
        default=2,
        description="Maximum retry attempts on transient LLM API errors",
    )

    # Deterministic Policy Engine Configuration (Pillar 8)
    policy_version: str = Field(
        default="WARDEN_POLICY_V1",
        description="Active deterministic policy version",
    )
    policy_max_payment_amount: float = Field(
        default=100000.0,
        description="Threshold amount in INR above which single-signature payments trigger review",
    )
    opa_url: str | None = Field(
        default=None,
        description="Optional external OPA HTTP server URL (defaults to embedded Rego evaluator)",
    )

    # Risk Fusion Configuration (Pillar 10)
    fusion_policy_version: str = Field(
        default="WARDEN_FUSION_V1",
        description="Active risk fusion policy version",
    )
    fusion_weight_semantic: float = Field(
        default=0.25,
        description="Weight assigned to semantic intent drift signals",
    )
    fusion_weight_behavior: float = Field(
        default=0.25,
        description="Weight assigned to behavioral anomaly signals",
    )
    fusion_weight_provenance: float = Field(
        default=0.20,
        description="Weight assigned to provenance and visual integrity signals",
    )
    fusion_weight_judge: float = Field(
        default=0.15,
        description="Weight assigned to contextual LLM Judge advisory reasoning",
    )
    fusion_weight_impact: float = Field(
        default=0.15,
        description="Weight assigned to simulated consequence impact",
    )
    fusion_threshold_allow: float = Field(
        default=30.0,
        description="Maximum composite risk score for ALLOW decision",
    )
    fusion_threshold_review: float = Field(
        default=70.0,
        description="Maximum composite risk score for REVIEW decision (>= threshold produces BLOCK)",
    )

    # Central Pipeline Orchestration Configuration
    pipeline_fail_fast: bool = Field(
        default=False,
        description="If true, stop pipeline immediately upon hard gate denial; if false, continue collecting evidence for full audit",
    )

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_environment(cls, v: str) -> str:
        if isinstance(v, str):
            return v.lower()
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retrieve cached application settings instance."""
    return Settings()
