import threading
from unittest.mock import patch

import pytest
from pydantic import BaseModel, ConfigDict

from app.brain.schemas import RiskLevel
from app.core.exceptions import SecurityPolicyError
from app.orchestrator.recovery_manager import RecoveryManager
from app.orchestrator.task_scheduler import TaskScheduler
from app.orchestrator.tool_registry import ToolDefinition, ToolRegistry
from app.orchestrator.workflow_engine import WorkflowEngine
from app.orchestrator.workflow_state import StepStatus, WorkflowStatus, WorkflowStep
from app.security.permission_policy import PermissionPolicy


class _EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _MsgArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient: str
    phone: str
    message: str


def test_scheduler_detects_cycles():
    sched = TaskScheduler()
    cyclic = [
        WorkflowStep(step_id="a", tool="t", depends_on=["b"]),
        WorkflowStep(step_id="b", tool="t", depends_on=["a"]),
    ]
    ok, err = sched.validate_dag(cyclic)
    assert ok is False
    assert "cyclic" in err.lower()


def test_recovery_manager_never_retries_external_impact_tools():
    rec = RecoveryManager()
    ext_step = WorkflowStep(
        step_id="s1",
        tool="whatsapp_send_message",
        risk_level="MEDIUM",
        requires_confirmation=True,
        max_retries=2,
        attempts=1,
    )
    assert rec.should_retry(ext_step, "network timeout") is False

    safe_step = WorkflowStep(
        step_id="s2",
        tool="file_search",
        risk_level="LOW",
        requires_confirmation=False,
        max_retries=2,
        attempts=1,
    )
    assert rec.should_retry(safe_step, "temporary read error") is True


def test_workflow_engine_parallel_deps_retries_and_approval_pause(client):
    reg = ToolRegistry()
    policy = PermissionPolicy()
    counter = {"flaky": 0, "parallel": []}
    lock = threading.Lock()

    def _flaky(_args):
        counter["flaky"] += 1
        if counter["flaky"] < 2:
            return {"success": False, "verified": False, "error": "temporary glitch"}
        return {"success": True, "verified": True, "note": "recovered on retry"}

    def _par(label):
        def _run(_args):
            with lock:
                counter["parallel"].append(label)
            return {"success": True, "verified": True, "note": label}
        return _run

    reg.register(ToolDefinition("flaky_read", "Flaky LOW read", _EmptyArgs, RiskLevel.LOW, False, False, 5.0, _flaky))
    reg.register(ToolDefinition("read_a", "Read A", _EmptyArgs, RiskLevel.LOW, False, False, 5.0, _par("a")))
    reg.register(ToolDefinition("read_b", "Read B", _EmptyArgs, RiskLevel.LOW, False, False, 5.0, _par("b")))
    reg.register(
        ToolDefinition(
            "whatsapp_send_message",
            "Mock WA send",
            _MsgArgs,
            RiskLevel.MEDIUM,
            True,
            False,
            5.0,
            lambda args: {"success": True, "verified": True, "note": f"handoff {args['recipient']}"},
        )
    )

    engine = WorkflowEngine(client.app.state.mongo, reg, policy)

    # Unapproved tool rejected
    with pytest.raises(SecurityPolicyError):
        engine.create_and_run("bad", [{"step_id": "x", "tool": "run_shell"}])

    wf = engine.create_and_run(
        "Parallel read, retry, then send WhatsApp",
        [
            {"step_id": "s_a", "tool": "read_a", "parallel_safe": True},
            {"step_id": "s_b", "tool": "read_b", "parallel_safe": True},
            {"step_id": "s_retry", "tool": "flaky_read", "depends_on": ["s_a", "s_b"], "max_retries": 2},
            {
                "step_id": "s_wa",
                "tool": "whatsapp_send_message",
                "depends_on": ["s_retry"],
                "arguments": {"recipient": "Rahul", "phone": "+919876543210", "message": "Hi!"},
            },
        ],
    )
    wf_id = wf["workflow_id"]
    try:
        assert wf["status"] == WorkflowStatus.WAITING_APPROVAL.value
        assert set(counter["parallel"]) == {"a", "b"}
        assert counter["flaky"] == 2
        wa_step = next(s for s in wf["steps"] if s["step_id"] == "s_wa")
        assert wa_step["status"] == StepStatus.WAITING_APPROVAL.value

        # Approve exact paused step
        done = engine.approve_step(wf_id, "s_wa")
        assert done["status"] == WorkflowStatus.COMPLETED.value

        # Replay approval must fail
        with pytest.raises(Exception):
            engine.approve_step(wf_id, "s_wa")
    finally:
        engine._collection().delete_one({"workflow_id": wf_id})


def test_workflow_api_pause_resume_cancel(client):
    res = client.post(
        "/api/v1/workflows/run",
        json={
            "user_request": "Check system and prepare WhatsApp",
            "steps": [
                {"step_id": "s1", "tool": "get_system_status"},
                {
                    "step_id": "s2",
                    "tool": "whatsapp_send_message",
                    "depends_on": ["s1"],
                    "arguments": {"recipient": "Test", "phone": "+919876543210", "message": "Hello"},
                },
            ],
        },
    )
    assert res.status_code == 200
    wf_id = res.json()["workflow_id"]
    try:
        assert res.json()["status"] == "waiting_approval"
        paused = client.post(f"/api/v1/workflows/{wf_id}/pause")
        assert paused.status_code == 200
        assert paused.json()["status"] == "paused"

        cancelled = client.post(f"/api/v1/workflows/{wf_id}/cancel")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

        listed = client.get("/api/v1/workflows").json()
        assert any(w["workflow_id"] == wf_id for w in listed)
    finally:
        client.app.state.workflow_engine._collection().delete_one({"workflow_id": wf_id})
