from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.brain.schemas import ParsedIntent, StepExecutionResult, TaskPlan, TaskStatus


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    idempotency_key: Optional[str] = Field(default=None, min_length=4, max_length=128)
    input_mode: Literal["text", "voice"] = "text"
    stt_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class AgentChatResponse(BaseModel):
    task_id: str
    response: str
    intent: ParsedIntent
    plan: TaskPlan
    status: TaskStatus
    requires_confirmation: bool
    blocked_reason: Optional[str] = None
    results: List[StepExecutionResult] = Field(default_factory=list)
    created_at: str
    updated_at: str


class AgentTaskRecord(BaseModel):
    task_id: str
    user_message: str
    intent: ParsedIntent
    plan: TaskPlan
    status: TaskStatus
    requires_confirmation: bool
    confirmation_decision: Optional[Literal["approved", "rejected"]] = None
    blocked_reason: Optional[str] = None
    response: str
    results: List[StepExecutionResult] = Field(default_factory=list)
    created_at: str
    updated_at: str


class ToolInfo(BaseModel):
    name: str
    description: str
    risk_level: str
    requires_confirmation: bool
    placeholder: bool
    parameters_schema: Dict[str, Any]
