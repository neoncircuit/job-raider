"""
Job Raider - FastAPI Web Application

Main FastAPI application for the Job Raider automated job application pipeline.
Provides REST API endpoints and WebSocket support for real-time pipeline monitoring.

Author: Job Raider
Date: 2026-04-21
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..utils.app_version import get_app_version
from ..utils.log_buffer import install_log_buffer
from ..utils.logger import Components, get_logger
from ..utils.sentry import init_sentry
from .auth import verify_api_key
from .models.responses import ErrorResponse
from .routes import (
    agents,
    applications,
    assessment,
    company_links,
    cover_letter,
    evaluation,
    hardware,
    jobs,
    logs,
    metrics,
    pipeline,
    profile,
    settings,
)
from .websocket.progress import manager

logger = get_logger(Components.SCRAPERS)

APP_VERSION = get_app_version()


# Store active pipeline runs
active_runs: Dict[str, Dict[str, Any]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    install_log_buffer()
    logger.info("Job Raider API starting up...")
    init_sentry()

    # Critical: Check available LLM providers
    await validate_llm_providers()

    # Initialize the multi-agent system. Non-fatal: the API still boots if the
    # agent system cannot start; agent endpoints return 503 until it is ready.
    try:
        from ..llm.router import create_router
        from .routes.agents import initialize_agent_system

        initialize_agent_system(create_router(prefer_local=True))
        logger.info("Multi-agent system initialized")
    except Exception as e:
        logger.warning(
            "Multi-agent system initialization failed (agent endpoints will "
            f"return 503): {e}"
        )

    yield
    logger.info("Job Raider API shutting down...")


async def validate_llm_providers():
    """
    Validate available LLM providers at startup.

    This is a critical safety check to ensure the application can function.
    If no providers are available, we log a warning but don't crash -
    the application will fail gracefully when LLM features are used.
    """
    logger.info("=== LLM Provider Validation ===")

    available_providers = []
    missing_providers = []

    # Check Ollama
    ollama_host = os.getenv("OLLAMA_HOST", "host.docker.internal:11434")
    try:
        import requests  # type: ignore[import-untyped]

        response = requests.get(
            f"http://{ollama_host.replace('http://', '')}/api/tags", timeout=3
        )
        if response.status_code == 200:
            models = response.json().get("models", [])
            available_providers.append(
                f"✅ Ollama ({ollama_host}): {len(models)} models"
            )
            if len(models) == 0:
                available_providers.append(
                    "  ⚠️  WARNING: Ollama connected but no models loaded!"
                )
        else:
            missing_providers.append(
                f"❌ Ollama ({ollama_host}): Returned status {response.status_code}"
            )
    except Exception as e:
        missing_providers.append(f"❌ Ollama ({ollama_host}): {str(e)[:50]}")

    # Check Anthropic
    if os.getenv("ANTHROPIC_API_KEY"):
        available_providers.append("✅ Anthropic: API key configured")
    else:
        missing_providers.append("❌ Anthropic: No API key (fallback unavailable)")

    # Check Gemini
    if os.getenv("GEMINI_API_KEY"):
        available_providers.append("✅ Gemini: API key configured")
    else:
        missing_providers.append("❌ Gemini: No API key (fallback unavailable)")

    # Report results
    logger.info("Available Providers:")
    for provider in available_providers:
        logger.info(f"  {provider}")

    if missing_providers:
        logger.warning("Missing Providers:")
        for provider in missing_providers:
            logger.warning(f"  {provider}")
        logger.warning("⚠️  WARNING: Application has limited LLM fallback options!")
        logger.warning(
            "   Set ANTHROPIC_API_KEY or GEMINI_API_KEY in .env for fallback"
        )

    if not available_providers:
        logger.error(
            "🚨 CRITICAL: No LLM providers available! Application will fail when LLM features are used."
        )

    logger.info("=== Provider Validation Complete ===")


def _parse_cors_origins() -> List[str]:
    """
    Build the CORS ``allow_origins`` list from the environment.

    ``CORS_ALLOWED_ORIGINS`` is a comma-separated list of origins. In
    development, when the variable is unset, safe local defaults are used.
    In production an unset variable yields an empty list so no cross-origin
    requests are permitted.

    ``FRONTEND_PORT`` (set by ``scripts/dev.sh`` when port 3000 is in use and
    the frontend moves to another port) adds the two loopback origins of that
    port. Only a plain port number from 1 to 65535 counts.

    Returns:
        List of allowed origin URLs.
    """
    raw = os.getenv("CORS_ALLOWED_ORIGINS", "")
    if raw:
        origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    elif os.getenv("ENVIRONMENT", "development").lower() == "development":
        origins = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    else:
        origins = []

    port = os.getenv("FRONTEND_PORT", "").strip()
    if port.isdigit() and 1 <= int(port) <= 65535:
        for origin in (f"http://localhost:{port}", f"http://127.0.0.1:{port}"):
            if origin not in origins:
                origins.append(origin)
    return origins


# Create FastAPI application
app = FastAPI(
    title="Job Raider API",
    description="Automated Job Application Pipeline",
    version=APP_VERSION,
    lifespan=lifespan,
)


def _allowed_hosts() -> List[str]:
    """
    Hostnames accepted by TrustedHostMiddleware.

    Defaults cover local and Compose (``localhost``, ``127.0.0.1``,
    ``backend``). FastAPI TestClient's ``testserver`` is not included;
    tests set ``ALLOWED_HOSTS`` in ``tests/conftest.py``. Override with
    comma-separated ``ALLOWED_HOSTS``.

    Returns:
        List of allowed host names (no ports).
    """
    raw = os.getenv(
        "ALLOWED_HOSTS",
        "localhost,127.0.0.1,backend",
    )
    return [h.strip() for h in raw.split(",") if h.strip()]


# Starlette runs the last-added middleware first. Add CORS, then TrustedHost,
# so the Host check rejects a bad Host before CORS answers a preflight.
app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts())


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Return a normalized error response for request validation failures.

    Args:
        request: The request that triggered the validation error.
        exc: The validation exception raised by FastAPI/Pydantic.

    Returns:
        JSONResponse with status 422 and an ErrorResponse payload.
    """
    error = ErrorResponse(
        error="Validation failed",
        message="The request body or parameters are invalid.",
        details={
            "errors": jsonable_encoder(exc.errors(), custom_encoder={Exception: str})
        },
    )
    return JSONResponse(
        status_code=422,
        content={
            "error": error.error,
            "message": error.message,
            "details": error.details,
            "timestamp": error.timestamp.isoformat(),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Return a normalized error response for explicit HTTPExceptions.

    Args:
        request: The request that triggered the exception.
        exc: The HTTPException raised by route handlers or dependencies.

    Returns:
        JSONResponse with the exception's status code and an ErrorResponse payload.
    """
    detail = exc.detail
    if not isinstance(detail, str):
        detail = str(detail)

    error = ErrorResponse(
        error="HTTP error",
        message=detail,
        details={"status_code": exc.status_code},
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": error.error,
            "message": error.message,
            "details": error.details,
            "timestamp": error.timestamp.isoformat(),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all handler for unhandled server errors.

    Args:
        request: The request that triggered the exception.
        exc: The unhandled exception.

    Returns:
        JSONResponse with status 500 and a sanitized ErrorResponse payload.
    """
    logger.error(f"Unhandled exception for {request.url}: {exc}", exc_info=True)
    error = ErrorResponse(
        error="Internal server error",
        message="An unexpected error occurred. Please try again later.",
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": error.error,
            "message": error.message,
            "timestamp": error.timestamp.isoformat(),
        },
    )


# Mount static files for simple frontend
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# Include routers — all protected by API key auth (WebSocket is excluded; it
# runs its own connect handshake before the auth header is available).
_auth = [Depends(verify_api_key)]

app.include_router(
    pipeline.router, prefix="/api/pipeline", tags=["Pipeline"], dependencies=_auth
)
app.include_router(
    profile.router, prefix="/api/profile", tags=["Profile"], dependencies=_auth
)
app.include_router(jobs.router, prefix="/api/jobs", tags=["Jobs"], dependencies=_auth)
app.include_router(
    company_links.router, prefix="/api/jobs", tags=["Jobs"], dependencies=_auth
)
app.include_router(
    cover_letter.router,
    prefix="/api/cover-letter",
    tags=["Cover Letter"],
    dependencies=_auth,
)
app.include_router(
    applications.router,
    prefix="/api/applications",
    tags=["Applications"],
    dependencies=_auth,
)
app.include_router(
    metrics.router, prefix="/api/metrics", tags=["Metrics"], dependencies=_auth
)
app.include_router(
    settings.router, prefix="/api/settings", tags=["Settings"], dependencies=_auth
)
app.include_router(
    assessment.router, prefix="/api/assessment", tags=["Assessment"], dependencies=_auth
)
app.include_router(logs.router, prefix="/api/logs", tags=["Logs"], dependencies=_auth)
app.include_router(
    hardware.router, prefix="/api/hardware", tags=["Hardware"], dependencies=_auth
)
app.include_router(
    evaluation.router, prefix="/api/evaluation", tags=["Evaluation"], dependencies=_auth
)
# The agents router declares its own prefix ("/api/agents") on the APIRouter
# itself (see routes/agents.py), so it is registered here WITHOUT a prefix to
# avoid double-prefixing to /api/api/agents.
app.include_router(agents.router, tags=["Agents"], dependencies=_auth)


@app.get("/")
async def root():
    """Root endpoint - redirect to API docs or simple UI."""
    index_path = static_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {
        "message": "Job Raider API",
        "docs": "/docs",
        "health": "/api/health",
        "resources": "/api/health/resources",
    }


@app.get("/api/health")
async def health_check():
    """
    Health check endpoint.

    Returns system health status including GPU, Ollama, and data directories.
    """
    from src.health.health_check import check_health

    report = check_health()
    return {
        "status": report["status"],
        "timestamp": report["timestamp"],
        "checks": report["checks"],
        "summary": report["summary"],
    }


@app.get("/api/health/resources")
async def health_resources():
    """
    Lightweight CPU / RAM / GPU snapshot for the sidebar meter.

    Reflects what the backend process (or container) can observe. No API key
    required, matching ``GET /api/health``.

    Returns:
        Dict with ``cpu``, ``ram``, and optional ``gpu`` sections.
    """
    from src.health.system_resources import get_system_resources

    return get_system_resources()


@app.get("/api/version")
async def version():
    """API version information."""
    return {
        "version": APP_VERSION,
        "name": "Job Raider API",
    }


@app.websocket("/api/pipeline/{run_id}/progress")
async def pipeline_progress(websocket: WebSocket, run_id: str):
    """
    WebSocket endpoint for real-time pipeline progress updates.

    Browsers always send ``Origin``. When present, it must be on the CORS
    allow list. A missing ``Origin`` is allowed for local non-browser clients
    (same rule as the frontend proxy guard).

    Args:
        websocket: WebSocket connection
        run_id: Pipeline run ID to monitor
    """
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in _parse_cors_origins():
        logger.warning(
            "Refusing pipeline WebSocket for run %s: Origin %r not allowed",
            run_id,
            origin,
        )
        await websocket.close(code=1008)
        return

    await manager.connect(run_id, websocket)
    try:
        while True:
            # Keep connection alive and handle incoming messages
            data = await websocket.receive_text()
            # Echo back or handle client messages if needed
            await manager.send_message(run_id, {"type": "ping", "data": data})
    except WebSocketDisconnect:
        manager.disconnect(run_id, websocket)
        logger.info(f"WebSocket disconnected for run {run_id}")
    except Exception as e:
        logger.error(f"WebSocket error for run {run_id}: {e}")
        manager.disconnect(run_id, websocket)


# Export for testing
__all__ = ["app", "active_runs"]
