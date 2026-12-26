from pathlib import Path
from unittest.mock import patch

from app.brain.schemas import PlannedStep, RiskLevel, TaskPlan, TaskStatus, IntentType
from app.orchestrator.executor import PlanExecutor
from app.orchestrator.tool_registry import ToolDefinition, ToolRegistry
from app.orchestrator.verification import ResultVerifier
from app.security.permissions import PermissionPolicy
from app.tools.browser.playwright_service import PlaywrightBrowserService
from app.tools.files.file_search import FileSearchService
from app.tools.files.folder_manager import FolderManager
from app.tools.windows.application_manager import WindowsApplicationManager
from app.tools.windows.keyboard_controller import KeyboardController
from app.tools.windows.system_info import WindowsSystemInfo
from pydantic import BaseModel, ConfigDict


class _SleepArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seconds: float


def test_application_allowlist_rejects_unknown_app():
    mgr = WindowsApplicationManager()
    res = mgr.open_application("totally_not_approved_binary")
    assert res["success"] is False
    assert res["verified"] is False
    assert "allowlist" in res["error"].lower()


def test_application_manager_protects_explorer_from_close():
    mgr = WindowsApplicationManager()
    res = mgr.close_application("explorer")
    assert res["success"] is False
    assert "protected" in res["error"].lower()


def test_folder_manager_blocks_system_directory():
    fm = FolderManager()
    res = fm.open_folder(r"C:\Windows\System32")
    assert res["success"] is False
    assert "outside approved" in res["error"].lower()


def test_file_search_finds_pdf_in_temp_approved_dir(tmp_path: Path):
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    pdf_file = downloads / "sample_report.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 test")
    txt_file = downloads / "notes.txt"
    txt_file.write_text("hello", encoding="utf-8")

    with patch("app.tools.files.folder_manager.get_approved_directories", return_value={"downloads": downloads}):
        svc = FileSearchService()
        res = svc.search_files(query="", location="Downloads", file_type="pdf")
        assert res["success"] is True
        assert res["verified"] is True
        assert res["count"] == 1
        assert res["files"][0]["name"] == "sample_report.pdf"


def test_windows_settings_rejects_unapproved_page():
    info = WindowsSystemInfo()
    res = info.open_settings("registry_editor")
    assert res["success"] is False
    assert "not approved" in res["error"].lower()


def test_playwright_rejects_non_http_url():
    svc = PlaywrightBrowserService()
    try:
        svc.navigate("file:///C:/Windows/win.ini")
        assert False, "Expected ValueError for file:// scheme"
    except ValueError as exc:
        assert "http" in str(exc).lower()


def test_keyboard_rejects_unapproved_shortcut():
    kb = KeyboardController()
    try:
        kb.press_shortcut("alt_f4_shutdown")
        assert False, "Expected ValueError for unapproved shortcut"
    except ValueError as exc:
        assert "not allowlisted" in str(exc).lower()


def test_executor_enforces_timeout():
    import time

    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name="slow_tool",
            description="Sleeps past timeout",
            input_schema=_SleepArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=0.15,
            handler=lambda args: (time.sleep(args["seconds"]), {"success": True, "verified": True})[1],
        )
    )
    executor = PlanExecutor(registry, ResultVerifier(), PermissionPolicy())
    try:
        plan = TaskPlan(
            intent=IntentType.SYSTEM_INFORMATION,
            steps=[PlannedStep(step_number=1, tool="slow_tool", arguments={"seconds": 0.6})],
            risk_level=RiskLevel.LOW,
        )
        status, results = executor.execute_plan(plan)
        assert status == TaskStatus.FAILED
        assert results[0].status == "failed"
        assert "timed out" in results[0].message.lower()
    finally:
        executor.shutdown()


def test_executor_respects_stop_agent():
    registry = ToolRegistry()
    executor = PlanExecutor(registry, ResultVerifier(), PermissionPolicy())

    def _stop_and_succeed(_args):
        executor.request_stop()
        return {"success": True, "verified": True, "note": "step 1 ok"}

    class _EmptyArgs(BaseModel):
        model_config = ConfigDict(extra="forbid")

    registry.register(
        ToolDefinition(
            name="step_one",
            description="Triggers stop after step 1",
            input_schema=_EmptyArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=2.0,
            handler=_stop_and_succeed,
        )
    )
    registry.register(
        ToolDefinition(
            name="step_two",
            description="Should be skipped after stop",
            input_schema=_EmptyArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=2.0,
            handler=lambda _a: {"success": True, "verified": True},
        )
    )
    try:
        plan = TaskPlan(
            intent=IntentType.MULTI_STEP_TASK,
            steps=[
                PlannedStep(step_number=1, tool="step_one", arguments={}),
                PlannedStep(step_number=2, tool="step_two", arguments={}),
            ],
            risk_level=RiskLevel.LOW,
        )
        status, results = executor.execute_plan(plan)
        assert status == TaskStatus.FAILED
        assert results[0].status == "completed"
        assert results[1].status == "skipped"
        assert "stopped" in results[1].message.lower()
    finally:
        executor.shutdown()


def test_phase3_tools_registered_and_stop_endpoint(client):
    tools = client.get("/api/v1/agent/tools").json()
    names = {t["name"] for t in tools}
    expected = {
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
    }
    assert expected.issubset(names)

    state = client.get("/api/v1/agent/execution/state")
    assert state.status_code == 200
    assert state.json()["is_running"] is False

    stopped = client.post("/api/v1/agent/stop")
    assert stopped.status_code == 200
    assert stopped.json()["stop_requested"] is True
