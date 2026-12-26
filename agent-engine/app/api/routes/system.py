import platform
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.core.logging import LOG_FILE, redact_secrets
from app.database.mongo import MongoManager
from app.schemas.system import SystemStatusResponse
from app.tools.windows.settings_manager import WindowsSettingsManager
from app.tools.windows.system_info import WindowsSystemInfo
from app.tools.windows.window_manager import WindowsWindowManager

router = APIRouter(prefix="/system", tags=["System"])


@router.get("/logs/recent", summary="Return recent redacted backend log lines")
def get_recent_logs() -> dict:
    if not LOG_FILE.is_file():
        return {"lines": []}
    lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
    return {"lines": [redact_secrets(line) for line in lines]}


@router.get("/snapshot", summary="Live Windows telemetry, active windows, and settings shortcuts")
def get_system_snapshot() -> dict:
    sys_info = WindowsSystemInfo()
    win_mgr = WindowsWindowManager()
    settings_mgr = WindowsSettingsManager()
    return {
        "metrics": sys_info.get_metrics(),
        "active_windows": win_mgr.list_windows(limit=15).get("windows", []),
        "settings_pages": settings_mgr.list_supported_pages(),
    }


@router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="Detailed backend and database status",
)
def get_system_status(request: Request) -> SystemStatusResponse:
    """Return runtime metadata and live local MongoDB connectivity diagnostics."""
    settings: Settings = request.app.state.settings
    mongo: MongoManager = request.app.state.mongo
    started_at: float = request.app.state.started_at

    db_status = mongo.check_connection()
    overall_status = "ok" if db_status.status == "connected" else "degraded"
    uptime = round(max(0.0, time.monotonic() - started_at), 2)

    return SystemStatusResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc).isoformat(),
        uptime_seconds=uptime,
        python_version=platform.python_version(),
        platform=platform.platform(),
        database=db_status,
    )
