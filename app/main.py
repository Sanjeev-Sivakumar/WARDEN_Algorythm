"""Application entry point and FastAPI initialization for WARDEN."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
import uvicorn
from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.exceptions import WardenError, WardenValidationError
from app.core.logging import get_logger, setup_logging

logger = get_logger("main")


def print_startup_banner(settings: Optional[Settings] = None) -> str:
    """Generate and display the WARDEN startup banner."""
    active_settings = settings or get_settings()
    banner = (
        "\n"
        "============================================================\n"
        f"{active_settings.app_name} v{active_settings.app_version}\n"
        "Runtime Governance Layer\n"
        f"Environment: {active_settings.environment}\n"
        "Status: READY\n"
        "============================================================"
    )
    print(banner)
    return banner


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan event handler for FastAPI application startup and shutdown."""
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info(
        "Initializing %s v%s in %s environment",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    print_startup_banner(settings)
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    active_settings = settings or get_settings()

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="Runtime Governance Layer for Autonomous Financial Agents",
        lifespan=lifespan,
    )

    # Custom Exception Handlers
    @app.exception_handler(WardenValidationError)
    async def validation_error_handler(
        request: Request, exc: WardenValidationError
    ) -> JSONResponse:
        logger.warning("Validation error on %s: %s", request.url.path, exc.message)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "ValidationError",
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(WardenError)
    async def warden_error_handler(
        request: Request, exc: WardenError
    ) -> JSONResponse:
        logger.error("WARDEN operational error on %s: %s", request.url.path, exc.message)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": exc.__class__.__name__,
                "message": exc.message,
                "details": exc.details,
            },
        )

    # Mount API Routes
    app.include_router(router)

    return app


app = create_app()


def start() -> None:
    """Start the WARDEN server using uvicorn."""
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
    )


if __name__ == "__main__":
    start()
