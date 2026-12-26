from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class WorkflowStep(BaseModel):
    step_id: str = Field(..., min_length=1, max_length=32)
    tool: str = Field(..., min_length=1, max_length=64)
    arguments: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    depends_on: List[str] = Field(default_factory=list)
    priority: int = Field(default=1, ge=1, le=5)
    parallel_safe: bool = False
    requires_confirmation: bool = False
    risk_level: str = "LOW"
    max_retries: int = Field(default=0, ge=0, le=3)
    attempts: int = 0
    status: StepStatus = StepStatus.PENDING
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    output: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


class WorkflowRecord(BaseModel):
    workflow_id: str
    user_request: str
    status: WorkflowStatus = WorkflowStatus.QUEUED
    steps: List[WorkflowStep] = Field(default_factory=list)
    summary: str = ""
    cancel_requested: bool = False
    paused: bool = False
    created_at: str
    updated_at: str
