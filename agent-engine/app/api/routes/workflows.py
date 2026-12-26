from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/workflows", tags=["Workflows"])


class WorkflowRunRequest(BaseModel):
    user_request: str = Field(..., min_length=2, max_length=1000)
    steps: List[Dict[str, Any]] = Field(..., min_length=1, max_length=12)


@router.post("/run", summary="Create and run a validated DAG workflow")
def run_workflow(payload: WorkflowRunRequest, request: Request) -> dict:
    return request.app.state.workflow_engine.create_and_run(
        user_request=payload.user_request,
        raw_steps=payload.steps,
    )


@router.get("", summary="List persisted workflow execution history")
def list_workflows(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
) -> list:
    return request.app.state.workflow_engine.list_workflows(limit=limit)


@router.get("/{workflow_id}", summary="Get workflow state and step checkpoints")
def get_workflow(workflow_id: str, request: Request) -> dict:
    wf = request.app.state.workflow_engine.get_workflow(workflow_id)
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_id}' not found.")
    return wf


@router.post("/{workflow_id}/approve/{step_id}", summary="Approve a paused external-impact step")
def approve_workflow_step(workflow_id: str, step_id: str, request: Request) -> dict:
    return request.app.state.workflow_engine.approve_step(workflow_id, step_id)


@router.post("/{workflow_id}/pause", summary="Pause a workflow")
def pause_workflow(workflow_id: str, request: Request) -> dict:
    return request.app.state.workflow_engine.pause(workflow_id)


@router.post("/{workflow_id}/resume", summary="Resume a paused workflow")
def resume_workflow(workflow_id: str, request: Request) -> dict:
    return request.app.state.workflow_engine.resume(workflow_id)


@router.post("/{workflow_id}/cancel", summary="Cancel a workflow")
def cancel_workflow(workflow_id: str, request: Request) -> dict:
    return request.app.state.workflow_engine.cancel(workflow_id)
