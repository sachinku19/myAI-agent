from typing import List

from fastapi import APIRouter, Query, Request

from app.orchestrator.task_manager import TaskManager
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    AgentTaskRecord,
    ToolInfo,
)

router = APIRouter(prefix="/agent", tags=["Agent"])


def _task_manager(request: Request) -> TaskManager:
    return request.app.state.task_manager


@router.post("/chat", response_model=AgentChatResponse, summary="Send command to NOVA AI brain")
async def agent_chat(payload: AgentChatRequest, request: Request) -> AgentChatResponse:
    record = await _task_manager(request).handle_chat(
        user_message=payload.message.strip(),
        idempotency_key=payload.idempotency_key,
        input_mode=payload.input_mode,
        stt_confidence=payload.stt_confidence,
    )
    return AgentChatResponse(
        task_id=record["task_id"],
        response=record["response"],
        intent=record["intent"],
        plan=record["plan"],
        status=record["status"],
        requires_confirmation=record["requires_confirmation"],
        blocked_reason=record.get("blocked_reason"),
        results=record.get("results", []),
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


@router.post(
    "/tasks/{task_id}/approve",
    response_model=AgentChatResponse,
    summary="Approve and execute a pending task",
)
def approve_task(task_id: str, request: Request) -> AgentChatResponse:
    record = _task_manager(request).approve_task(task_id)
    return AgentChatResponse(
        task_id=record["task_id"],
        response=record["response"],
        intent=record["intent"],
        plan=record["plan"],
        status=record["status"],
        requires_confirmation=record["requires_confirmation"],
        blocked_reason=record.get("blocked_reason"),
        results=record.get("results", []),
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


@router.post(
    "/tasks/{task_id}/reject",
    response_model=AgentChatResponse,
    summary="Reject a pending task",
)
def reject_task(task_id: str, request: Request) -> AgentChatResponse:
    record = _task_manager(request).reject_task(task_id)
    return AgentChatResponse(
        task_id=record["task_id"],
        response=record["response"],
        intent=record["intent"],
        plan=record["plan"],
        status=record["status"],
        requires_confirmation=record["requires_confirmation"],
        blocked_reason=record.get("blocked_reason"),
        results=record.get("results", []),
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


@router.get("/tasks", response_model=List[AgentTaskRecord], summary="List persisted task history")
def list_tasks(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> List[AgentTaskRecord]:
    records = _task_manager(request).list_tasks(limit=limit)
    return [AgentTaskRecord.model_validate(r) for r in records]


@router.get("/tools", response_model=List[ToolInfo], summary="List approved registered tools")
def list_tools(request: Request) -> List[ToolInfo]:
    tools = _task_manager(request).list_tools()
    return [ToolInfo.model_validate(t) for t in tools]


@router.post("/stop", summary="Emergency Stop Agent signal")
def stop_agent(request: Request) -> dict:
    return _task_manager(request).stop_agent()


@router.get("/execution/state", summary="Current agent tool execution state")
def get_execution_state(request: Request) -> dict:
    return _task_manager(request).get_execution_state()
