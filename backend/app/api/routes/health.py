"""Health-check routes.

Used to verify that the backend is running, reachable, and reporting its
configuration correctly. The frontend's connection status indicator polls
this route.
"""

import time

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    app_name: str
    app_version: str
    environment: str
    timestamp: float


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        app_version=settings.app_version,
        environment=settings.environment,
        timestamp=time.time(),
    )
