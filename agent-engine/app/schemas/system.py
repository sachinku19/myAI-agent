from typing import Literal, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for GET /health."""

    status: Literal["ok", "degraded"] = Field(..., description="Overall API health state.")
    service: str = Field(..., description="Service name.")
    version: str = Field(..., description="Service semantic version.")
    timestamp: str = Field(..., description="UTC ISO-8601 timestamp.")


class DatabaseStatus(BaseModel):
    """Connection diagnostics for local MongoDB."""

    status: Literal["connected", "disconnected", "degraded"]
    engine: Literal["mongodb"] = "mongodb"
    database: str
    latency_ms: Optional[float] = None
    error: Optional[str] = None


class SystemStatusResponse(BaseModel):
    """Response schema for GET /api/v1/system/status."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: str
    uptime_seconds: float
    python_version: str
    platform: str
    database: DatabaseStatus
