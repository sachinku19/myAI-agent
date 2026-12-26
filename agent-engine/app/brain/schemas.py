from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class IntentType(str, Enum):
    OPEN_APPLICATION = "OPEN_APPLICATION"
    CLOSE_APPLICATION = "CLOSE_APPLICATION"
    SEARCH_FILES = "SEARCH_FILES"
    OPEN_FOLDER = "OPEN_FOLDER"
    BROWSER_SEARCH = "BROWSER_SEARCH"
    SYSTEM_INFORMATION = "SYSTEM_INFORMATION"
    SYSTEM_SETTINGS = "SYSTEM_SETTINGS"
    GENERAL_QUESTION = "GENERAL_QUESTION"
    MULTI_STEP_TASK = "MULTI_STEP_TASK"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class TaskStatus(str, Enum):
    PENDING_CONFIRMATION = "pending_confirmation"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"
    BLOCKED = "blocked"
    CLARIFICATION_NEEDED = "clarification_needed"
    ANSWERED = "answered"


RISK_ORDER: Dict[RiskLevel, int] = {
    RiskLevel.LOW: 1,
    RiskLevel.MEDIUM: 2,
    RiskLevel.HIGH: 3,
}


def max_risk(levels: List[RiskLevel]) -> RiskLevel:
    if not levels:
        return RiskLevel.LOW
    return max(levels, key=lambda r: RISK_ORDER[r])


class ParsedIntent(BaseModel):
    """Structured natural-language understanding output validated from the LLM."""

    intent: IntentType
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    summary: str = Field(..., min_length=1, max_length=300)
    application: Optional[str] = None
    target: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    required_tools: List[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    requires_confirmation: bool = False
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    unsupported_reason: Optional[str] = None

    @field_validator("required_tools")
    @classmethod
    def normalize_tools(cls, tools: List[str]) -> List[str]:
        return [t.strip().lower() for t in tools if isinstance(t, str) and t.strip()]


class RawPlannedStep(BaseModel):
    """Unverified step proposed by the LLM before registry & policy validation."""

    tool: str = Field(..., min_length=1, max_length=64)
    arguments: Dict[str, Any] = Field(default_factory=dict)
    description: str = Field(default="", max_length=300)


class RawTaskPlan(BaseModel):
    """Raw structured plan returned by the LLM."""

    intent: IntentType
    steps: List[RawPlannedStep] = Field(default_factory=list)
    reasoning: str = Field(default="", max_length=500)
    assistant_response: Optional[str] = Field(default=None, max_length=1000)


class PlannedStep(BaseModel):
    """Validated, allowlisted step enriched with registry risk metadata."""

    step_number: int = Field(..., ge=1)
    tool: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    risk_level: RiskLevel = RiskLevel.LOW
    requires_confirmation: bool = False


class TaskPlan(BaseModel):
    """Validated execution plan ready for policy gating or orchestration."""

    intent: IntentType
    steps: List[PlannedStep] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    requires_confirmation: bool = False
    reasoning: str = ""


class StepExecutionResult(BaseModel):
    """Outcome of a single executed tool step with verification metadata."""

    step_number: int
    tool: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    status: Literal["completed", "failed", "skipped"]
    placeholder: bool = False
    verified: bool = False
    message: str
    output: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
