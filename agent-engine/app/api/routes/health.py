from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.schemas.system import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def get_health(request: Request) -> HealthResponse:
    """Return lightweight liveness status for the NOVA AI backend."""
    settings: Settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
