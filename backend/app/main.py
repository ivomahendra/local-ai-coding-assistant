"""FastAPI application entry point."""

from fastapi import FastAPI

from backend.app.config import get_settings

settings = get_settings()
app = FastAPI(
    title="Local AI Coding Assistant API",
    version="0.1.0",
    description="Local-first API for the VS Code coding assistant.",
)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Return process health without probing external services."""

    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
    }
