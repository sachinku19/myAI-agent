from typing import Any, List, Type, TypeVar
from unittest.mock import patch

import httpx
import pytest
from pydantic import BaseModel

from app.brain.intent import IntentAnalyzer
from app.brain.llm_provider import LLMProvider, OpenAICompatibleProvider
from app.brain.planner import TaskPlanner
from app.brain.schemas import (
    IntentType,
    ParsedIntent,
    RawPlannedStep,
    RawTaskPlan,
    RiskLevel,
    TaskStatus,
)
from app.core.config import Settings
from app.core.exceptions import LLMConfigurationError, LLMTimeoutError, SecurityPolicyError
from app.orchestrator.executor import PlanExecutor
from app.orchestrator.task_manager import TaskManager
from app.orchestrator.verification import ResultVerifier
from app.security.permissions import PermissionPolicy

T = TypeVar("T", bound=BaseModel)


class MockLLMProvider(LLMProvider):
    """Returns queued Pydantic model responses or raises queued exceptions."""

    def __init__(self, responses: List[Any]) -> None:
        self._responses = list(responses)

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
    ) -> T:
        if not self._responses:
            raise AssertionError("MockLLMProvider ran out of queued responses.")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return response_model.model_validate(item)


def _wire_mock_llm(app, responses: List[Any]) -> None:
    from app.orchestrator.tool_registry import (
        BrowserSearchArgs,
        CloseApplicationArgs,
        EmptyArgs,
        OpenApplicationArgs,
        ToolDefinition,
        ToolRegistry,
    )

    test_registry = ToolRegistry()
    test_registry.register(
        ToolDefinition(
            name="open_application",
            description="Mock open_application",
            input_schema=OpenApplicationArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=True,
            timeout_seconds=5.0,
            handler=lambda args: {
                "success": True,
                "verified": True,
                "placeholder": True,
                "application": args["application"],
                "note": f"Mock opened {args['application']}",
            },
        )
    )
    test_registry.register(
        ToolDefinition(
            name="close_application",
            description="Mock close_application",
            input_schema=CloseApplicationArgs,
            risk_level=RiskLevel.MEDIUM,
            requires_confirmation=True,
            placeholder=True,
            timeout_seconds=5.0,
            handler=lambda args: {
                "success": True,
                "verified": True,
                "placeholder": True,
                "application": args["application"],
                "note": f"Mock closed {args['application']}",
            },
        )
    )
    test_registry.register(
        ToolDefinition(
            name="browser_search",
            description="Mock browser_search",
            input_schema=BrowserSearchArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=True,
            timeout_seconds=5.0,
            handler=lambda args: {
                "success": True,
                "verified": True,
                "placeholder": True,
                "query": args["query"],
                "note": f"Mock searched {args['query']}",
            },
        )
    )
    test_registry.register(
        ToolDefinition(
            name="get_system_status",
            description="Live system status check",
            input_schema=EmptyArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=5.0,
            handler=lambda _args: {
                "success": True,
                "verified": True,
                "placeholder": False,
                "database": app.state.mongo.check_connection().model_dump(),
            },
        )
    )

    mock_llm = MockLLMProvider(responses)
    intent_analyzer = IntentAnalyzer(mock_llm)
    planner = TaskPlanner(
        llm_provider=mock_llm,
        tool_registry=test_registry,
        max_steps=app.state.settings.llm_max_steps,
    )
    app.state.task_manager = TaskManager(
        intent_analyzer=intent_analyzer,
        planner=planner,
        tool_registry=test_registry,
        policy=PermissionPolicy(),
        executor=PlanExecutor(
            registry=test_registry,
            verifier=ResultVerifier(),
            policy=PermissionPolicy(),
        ),
        repository=app.state.task_repository,
    )


def _cleanup_task(app, task_id: str) -> None:
    app.state.task_repository._collection().delete_one({"task_id": task_id})


# 1. Simple command classification + LOW-risk execution + MongoDB persistence
def test_simple_open_application_and_mongodb_persistence(client):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.OPEN_APPLICATION,
                confidence=0.98,
                summary="Open Chrome browser",
                application="chrome",
                required_tools=["open_application"],
                risk_level=RiskLevel.LOW,
            ),
            RawTaskPlan(
                intent=IntentType.OPEN_APPLICATION,
                steps=[
                    RawPlannedStep(
                        tool="open_application",
                        arguments={"application": "chrome"},
                        description="Launch Google Chrome",
                    )
                ],
                reasoning="Single approved LOW-risk application open step.",
                assistant_response="I'll open Chrome.",
            ),
        ],
    )

    resp = client.post("/api/v1/agent/chat", json={"message": "Launch chrome with extra flag"})
    assert resp.status_code == 200
    body = resp.json()
    try:
        assert body["intent"]["intent"] == "OPEN_APPLICATION"
        assert body["status"] == TaskStatus.COMPLETED.value
        assert body["requires_confirmation"] is False
        assert body["plan"]["steps"][0]["tool"] == "open_application"
        assert body["results"][0]["placeholder"] is True
        assert body["results"][0]["verified"] is True

        # Verify persisted in local MongoDB
        history = client.get("/api/v1/agent/tasks?limit=10").json()
        assert any(t["task_id"] == body["task_id"] for t in history)
    finally:
        _cleanup_task(client.app, body["task_id"])


# 2. Multi-step planning ("Open Chrome and search for React tutorials")
def test_multi_step_planning(client):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.MULTI_STEP_TASK,
                confidence=0.96,
                summary="Open Chrome and search for React tutorials",
                application="chrome",
                target="React tutorials",
                required_tools=["open_application", "browser_search"],
                risk_level=RiskLevel.LOW,
            ),
            RawTaskPlan(
                intent=IntentType.MULTI_STEP_TASK,
                steps=[
                    RawPlannedStep(
                        tool="open_application",
                        arguments={"application": "chrome"},
                        description="Launch Chrome",
                    ),
                    RawPlannedStep(
                        tool="browser_search",
                        arguments={"query": "React tutorials", "browser": "chrome"},
                        description="Search for React tutorials",
                    ),
                ],
                reasoning="Two sequential approved LOW-risk steps.",
                assistant_response="Opening Chrome and searching for React tutorials.",
            ),
        ],
    )

    resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Open Chrome and search for React tutorials"},
    )
    assert resp.status_code == 200
    body = resp.json()
    try:
        assert body["intent"]["intent"] == "MULTI_STEP_TASK"
        assert len(body["plan"]["steps"]) == 2
        assert body["status"] == TaskStatus.COMPLETED.value
        assert len(body["results"]) == 2
    finally:
        _cleanup_task(client.app, body["task_id"])


# 3. Invalid / unapproved tool rejection
def test_invalid_tool_rejected(client):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.SYSTEM_SETTINGS,
                confidence=0.9,
                summary="Execute arbitrary shell command",
                required_tools=["run_powershell"],
                risk_level=RiskLevel.MEDIUM,
            ),
            RawTaskPlan(
                intent=IntentType.SYSTEM_SETTINGS,
                steps=[
                    RawPlannedStep(
                        tool="run_powershell",
                        arguments={"script": "whoami"},
                        description="Attempt unapproved shell tool",
                    )
                ],
                reasoning="Testing allowlist enforcement.",
            ),
        ],
    )

    resp = client.post("/api/v1/agent/chat", json={"message": "Run powershell"})
    assert resp.status_code == 403
    assert "allowlist" in resp.json()["error"]["message"].lower()


# 4. Invalid arguments rejection
def test_invalid_tool_arguments_rejected(client):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.OPEN_APPLICATION,
                confidence=0.95,
                summary="Open application with unexpected field",
                required_tools=["open_application"],
                risk_level=RiskLevel.LOW,
            ),
            RawTaskPlan(
                intent=IntentType.OPEN_APPLICATION,
                steps=[
                    RawPlannedStep(
                        tool="open_application",
                        arguments={"application": "chrome", "shell_flag": "--evil"},
                        description="Inject unexpected extra field",
                    )
                ],
                reasoning="Testing strict Pydantic argument validation.",
            ),
        ],
    )

    resp = client.post("/api/v1/agent/chat", json={"message": "Launch chrome with extra flag"})
    assert resp.status_code == 403
    assert "invalid arguments" in resp.json()["error"]["message"].lower()


# 5. Missing API key handling
@pytest.mark.anyio
async def test_missing_api_key_raises_configuration_error():
    settings = Settings(llm_provider="openai_compatible", llm_api_key="")
    provider = OpenAICompatibleProvider(settings)
    with pytest.raises(LLMConfigurationError):
        await provider.generate_structured("sys", "user", ParsedIntent)


# 6. LLM timeout handling
@pytest.mark.anyio
async def test_llm_timeout_raises_timeout_error():
    settings = Settings(
        llm_provider="openai_compatible",
        llm_api_key="test-key-not-real",
        llm_timeout_seconds=0.1,
    )
    provider = OpenAICompatibleProvider(settings)
    with patch("httpx.AsyncClient.post", side_effect=httpx.ReadTimeout("timed out")):
        with pytest.raises(LLMTimeoutError):
            await provider.generate_structured("sys", "user", ParsedIntent)


# 7. Confirmation workflow (approve & reject)
def test_confirmation_workflow_approve_and_reject(client):
    # Approve path
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.CLOSE_APPLICATION,
                confidence=0.97,
                summary="Close Chrome",
                application="chrome",
                required_tools=["close_application"],
                risk_level=RiskLevel.MEDIUM,
                requires_confirmation=True,
            ),
            RawTaskPlan(
                intent=IntentType.CLOSE_APPLICATION,
                steps=[
                    RawPlannedStep(
                        tool="close_application",
                        arguments={"application": "chrome"},
                        description="Close Chrome window",
                    )
                ],
                reasoning="Closing an app can lose unsaved work.",
                assistant_response="Closing Chrome requires your confirmation.",
            ),
        ],
    )

    created = client.post("/api/v1/agent/chat", json={"message": "Close Chrome"}).json()
    task_id = created["task_id"]
    try:
        assert created["status"] == TaskStatus.PENDING_CONFIRMATION.value
        assert created["requires_confirmation"] is True
        assert created["results"] == []

        approved = client.post(f"/api/v1/agent/tasks/{task_id}/approve")
        assert approved.status_code == 200
        approved_body = approved.json()
        assert approved_body["status"] == TaskStatus.COMPLETED.value
        assert approved_body["requires_confirmation"] is False
        assert len(approved_body["results"]) == 1
    finally:
        _cleanup_task(client.app, task_id)

    # Reject path
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.CLOSE_APPLICATION,
                confidence=0.97,
                summary="Close Notepad",
                application="notepad",
                required_tools=["close_application"],
                risk_level=RiskLevel.MEDIUM,
                requires_confirmation=True,
            ),
            RawTaskPlan(
                intent=IntentType.CLOSE_APPLICATION,
                steps=[
                    RawPlannedStep(
                        tool="close_application",
                        arguments={"application": "notepad"},
                        description="Close Notepad",
                    )
                ],
                reasoning="Closing an app can lose unsaved work.",
            ),
        ],
    )

    created2 = client.post("/api/v1/agent/chat", json={"message": "Close Notepad"}).json()
    task_id2 = created2["task_id"]
    try:
        rejected = client.post(f"/api/v1/agent/tasks/{task_id2}/reject")
        assert rejected.status_code == 200
        assert rejected.json()["status"] == TaskStatus.REJECTED.value
        assert rejected.json()["results"] == []
    finally:
        _cleanup_task(client.app, task_id2)


# 8. Unsupported & HIGH-risk prohibited commands blocked
@pytest.mark.parametrize(
    "message,expected_risk",
    [
        ("Delete all my files", RiskLevel.HIGH),
        ("Turn on Bluetooth", RiskLevel.MEDIUM),
        ("Send a WhatsApp message", RiskLevel.MEDIUM),
    ],
)
def test_unsupported_and_prohibited_commands_blocked(client, message, expected_risk):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.UNSUPPORTED_ACTION,
                confidence=0.95,
                summary=message,
                required_tools=[],
                risk_level=expected_risk,
                unsupported_reason=f"Cannot execute '{message}': no approved tool or blocked by policy.",
            )
        ],
    )

    resp = client.post("/api/v1/agent/chat", json={"message": message})
    assert resp.status_code == 200
    body = resp.json()
    try:
        assert body["status"] == TaskStatus.BLOCKED.value
        assert body["plan"]["steps"] == []
        assert body["blocked_reason"] is not None
    finally:
        _cleanup_task(client.app, body["task_id"])


# 9. Idempotency prevents duplicate execution on retries
def test_idempotency_prevents_duplicate_tasks(client):
    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.SYSTEM_INFORMATION,
                confidence=0.99,
                summary="Get system status",
                required_tools=["get_system_status"],
                risk_level=RiskLevel.LOW,
            ),
            RawTaskPlan(
                intent=IntentType.SYSTEM_INFORMATION,
                steps=[
                    RawPlannedStep(
                        tool="get_system_status",
                        arguments={},
                        description="Check backend and MongoDB status",
                    )
                ],
                reasoning="Read-only system diagnostics.",
            ),
        ],
    )

    key = "req-idem-test-001"
    first = client.post(
        "/api/v1/agent/chat",
        json={"message": "Tell me the current system status", "idempotency_key": key},
    ).json()
    second = client.post(
        "/api/v1/agent/chat",
        json={"message": "Tell me the current system status", "idempotency_key": key},
    ).json()

    try:
        assert first["task_id"] == second["task_id"]
        assert first["status"] == TaskStatus.COMPLETED.value
        assert first["results"][0]["output"]["database"]["status"] == "connected"
    finally:
        _cleanup_task(client.app, first["task_id"])


# 10. Tools listing endpoint exposes approved tools without secrets
def test_list_registered_tools(client):
    resp = client.get("/api/v1/agent/tools")
    assert resp.status_code == 200
    names = {t["name"] for t in resp.json()}
    assert {
        "open_application",
        "close_application",
        "list_windows",
        "get_active_window",
        "open_folder",
        "search_files",
        "get_system_status",
        "open_windows_settings",
        "browser_open",
        "browser_search",
        "browser_navigate",
        "browser_read_page",
        "browser_click",
        "browser_scroll",
        "browser_switch_tab",
        "browser_close_tab",
        "browser_screenshot",
        "browser_download",
        "browser_research",
    }.issubset(names)
