from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Type

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.brain.file_assistant import FileAssistant
from app.brain.research_assistant import ResearchAssistant
from app.brain.schemas import RiskLevel
from app.core.exceptions import SecurityPolicyError
from app.database.mongo import MongoManager
from app.tools.browser.browser_actions import BrowserActionsService
from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.browser.page_reader import PageReader
from app.tools.browser.search_engine import WebSearchService
from app.tools.communication.call_manager import CallManager
from app.tools.communication.email_manager import EmailManager
from app.tools.communication.whatsapp_manager import WhatsAppManager
from app.tools.files.document_reader import DocumentReader
from app.tools.files.file_intelligence import FileIntelligenceEngine
from app.tools.files.folder_manager import FolderManager
from app.tools.media.media_manager import MediaManager
from app.tools.windows.application_manager import WindowsApplicationManager
from app.tools.windows.system_info import WindowsSystemInfo
from app.tools.windows.window_manager import WindowsWindowManager


# --- Tool-specific Pydantic input schemas ---

class OpenApplicationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application: str = Field(..., min_length=1, max_length=80)


class CloseApplicationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application: str = Field(..., min_length=1, max_length=80)
    force: bool = Field(default=False)


class ListWindowsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=30, ge=1, le=100)


class GetActiveWindowArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OpenFolderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    folder: str = Field(..., min_length=1, max_length=200)


class SearchFilesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(default="", max_length=120)
    location: str = Field(default="Downloads", max_length=120)
    file_type: Optional[str] = Field(default=None, max_length=20)
    sort_by: str = Field(default="modified_desc", max_length=32)
    min_size_bytes: Optional[int] = Field(default=None, ge=0)
    max_size_bytes: Optional[int] = Field(default=None, ge=0)
    limit: int = Field(default=20, ge=1, le=100)


class FilePathArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(..., min_length=1, max_length=400)


class FileListArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    folder: str = Field(default="Downloads", min_length=1, max_length=200)
    limit: int = Field(default=40, ge=1, le=100)


class DuplicateSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    location: str = Field(default="Pictures", max_length=120)
    file_type: Optional[str] = Field(default=None, max_length=20)


class DocumentReadArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(..., min_length=1, max_length=400)
    max_chars: int = Field(default=4000, ge=200, le=12000)


class FolderCreateArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parent: str = Field(..., min_length=1, max_length=200)
    name: str = Field(..., min_length=1, max_length=100)


class FolderRenameArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(..., min_length=1, max_length=400)
    new_name: str = Field(..., min_length=1, max_length=100)


class FileTransferArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(..., min_length=1, max_length=400)
    destination_folder: str = Field(..., min_length=1, max_length=200)
    overwrite: bool = Field(default=False)


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OpenWindowsSettingsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: str = Field(..., min_length=1, max_length=40)


# Phase 5 Browser Intelligence schemas

class BrowserOpenArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: Optional[str] = Field(default=None, max_length=500)


class BrowserSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(..., min_length=1, max_length=240)
    engine: str = Field(default="bing", max_length=20)
    max_results: int = Field(default=6, ge=1, le=12)
    browser: Optional[str] = Field(default="default", max_length=40)


class BrowserNavigateArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(..., min_length=8, max_length=500)


class BrowserReadPageArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_chars: int = Field(default=3000, ge=200, le=8000)


class BrowserClickArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(..., min_length=1, max_length=120)
    role: str = Field(default="link", max_length=20)


class BrowserScrollArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    direction: str = Field(default="down", max_length=20)
    amount: int = Field(default=600, ge=100, le=2500)


class BrowserSwitchTabArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: Optional[int] = Field(default=None, ge=0, le=50)
    title_contains: Optional[str] = Field(default=None, max_length=120)


class BrowserCloseTabArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: Optional[int] = Field(default=None, ge=0, le=50)


class BrowserScreenshotArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_page: bool = Field(default=False)


class BrowserDownloadArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(..., min_length=8, max_length=500)


class BrowserResearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(..., min_length=2, max_length=240)
    max_sources: int = Field(default=3, ge=1, le=4)
    engine: str = Field(default="bing", max_length=20)


# Phase 8 Media & Communication schemas

class MediaQueryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(..., min_length=1, max_length=200)
    max_results: int = Field(default=5, ge=1, le=10)


class MediaControlArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(..., min_length=2, max_length=24)
    steps: int = Field(default=2, ge=1, le=10)


class WhatsAppPrepareArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient: str = Field(..., min_length=1, max_length=120)
    message: str = Field(..., min_length=1, max_length=2000)
    phone: Optional[str] = Field(default=None, max_length=32)


class WhatsAppSendArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient: str = Field(..., min_length=1, max_length=120)
    phone: str = Field(..., min_length=7, max_length=32)
    message: str = Field(..., min_length=1, max_length=2000)


class EmailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: str = Field(..., min_length=3, max_length=200)
    subject: str = Field(default="", max_length=200)
    body: str = Field(..., min_length=1, max_length=2000)


class CallArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient: str = Field(..., min_length=1, max_length=120)
    phone: str = Field(..., min_length=7, max_length=32)


ToolHandler = Callable[[Dict[str, Any]], Dict[str, Any]]


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata and execution handler for an approved NOVA AI tool."""

    name: str
    description: str
    input_schema: Type[BaseModel]
    risk_level: RiskLevel
    requires_confirmation: bool
    placeholder: bool
    timeout_seconds: float
    handler: ToolHandler

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "risk_level": self.risk_level.value,
            "requires_confirmation": self.requires_confirmation,
            "placeholder": self.placeholder,
            "timeout_seconds": self.timeout_seconds,
            "parameters_schema": self.input_schema.model_json_schema(),
        }


class ToolRegistry:
    """Central allowlist registry for approved agent tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        normalized = tool.name.strip().lower()
        if normalized in self._tools:
            raise ValueError(f"Tool '{normalized}' is already registered.")
        self._tools[normalized] = tool

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name.strip().lower())

    def list_tools(self) -> List[ToolDefinition]:
        return list(self._tools.values())

    def list_public_tools(self) -> List[Dict[str, Any]]:
        return [t.to_public_dict() for t in self._tools.values()]

    def validate_arguments(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        tool = self.get(tool_name)
        if tool is None:
            raise SecurityPolicyError(f"Tool '{tool_name}' is not in the approved allowlist.")
        try:
            validated = tool.input_schema.model_validate(arguments)
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {"msg": "Invalid arguments"}
            field = ".".join(str(p) for p in first.get("loc", []))
            raise SecurityPolicyError(
                f"Invalid arguments for tool '{tool.name}'"
                + (f" ({field}: {first.get('msg')})" if field else f": {first.get('msg')}")
            ) from exc
        return validated.model_dump()


def build_default_tool_registry(
    mongo: MongoManager,
    browser_manager: Optional[BrowserSessionManager] = None,
    research_assistant: Optional[ResearchAssistant] = None,
    file_assistant: Optional[FileAssistant] = None,
) -> ToolRegistry:
    """Register all Windows, file intelligence, document, and browser tools."""
    registry = ToolRegistry()

    app_manager = WindowsApplicationManager()
    window_manager = WindowsWindowManager()
    system_info = WindowsSystemInfo()
    folder_manager = FolderManager()
    file_intel = FileIntelligenceEngine(folder_manager)
    doc_reader = DocumentReader(folder_manager)

    browser = browser_manager or BrowserSessionManager()
    search_service = WebSearchService(browser)
    page_reader = PageReader(browser)
    browser_actions = BrowserActionsService(browser)
    media_manager = MediaManager(browser)
    whatsapp_manager = WhatsAppManager()
    email_manager = EmailManager()
    call_manager = CallManager()

    def _get_system_status(_args: Dict[str, Any]) -> Dict[str, Any]:
        db_status = mongo.check_connection()
        metrics = system_info.get_metrics()
        return {
            "success": True,
            "verified": True,
            "action": "get_system_status",
            "database": db_status.model_dump(),
            "system": metrics,
            "overall_status": "ok" if db_status.status == "connected" else "degraded",
            "placeholder": False,
        }

    # --- Windows App & Window Tools ---
    registry.register(ToolDefinition(
        name="open_application",
        description="Open an approved Windows application (chrome, edge, notepad, calculator, explorer, vscode, whatsapp) and verify it started.",
        input_schema=OpenApplicationArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=12.0,
        handler=lambda args: app_manager.open_application(args["application"]),
    ))
    registry.register(ToolDefinition(
        name="close_application",
        description="Gracefully close an approved running Windows application (requires explicit user confirmation).",
        input_schema=CloseApplicationArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=12.0,
        handler=lambda args: app_manager.close_application(
            args["application"], force=bool(args.get("force", False))
        ),
    ))
    registry.register(ToolDefinition(
        name="list_windows",
        description="List currently visible Windows application window titles and states.",
        input_schema=ListWindowsArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=lambda args: window_manager.list_windows(limit=args.get("limit", 30)),
    ))
    registry.register(ToolDefinition(
        name="get_active_window",
        description="Identify the currently focused foreground window on Windows.",
        input_schema=GetActiveWindowArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda _args: window_manager.get_active_window(),
    ))
    registry.register(ToolDefinition(
        name="get_active_windows",
        description="Alias returning currently visible Windows application windows.",
        input_schema=ListWindowsArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=lambda args: window_manager.list_windows(limit=args.get("limit", 30)),
    ))

    # --- System & Settings Tools ---
    registry.register(ToolDefinition(
        name="get_system_status",
        description="Read live NOVA AI backend, MongoDB, CPU, memory, disk, network, and battery status.",
        input_schema=EmptyArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=_get_system_status,
    ))
    registry.register(ToolDefinition(
        name="get_system_information",
        description="Read full Windows version, CPU, RAM, disk, battery, network status, and local date/time.",
        input_schema=EmptyArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=_get_system_status,
    ))
    registry.register(ToolDefinition(
        name="get_battery_status",
        description="Read battery percentage and charging state when available.",
        input_schema=EmptyArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda _args: system_info.get_battery_status(),
    ))
    registry.register(ToolDefinition(
        name="get_disk_information",
        description="Read free, used, and total disk space on the system drive.",
        input_schema=EmptyArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda _args: system_info.get_disk_info(),
    ))
    registry.register(ToolDefinition(
        name="open_windows_settings",
        description="Open a safe Windows Settings page (settings, bluetooth, display, sound, wifi, network, windows_update, apps, storage, personalization).",
        input_schema=OpenWindowsSettingsArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: system_info.open_settings(args["page"]),
    ))

    # --- Phase 6 File Intelligence & Folder Tools ---
    registry.register(ToolDefinition(
        name="open_folder",
        description="Open an approved user folder (Downloads, Documents, Desktop, Pictures, Music, Videos) in File Explorer.",
        input_schema=OpenFolderArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: folder_manager.open_folder(args["folder"]),
    ))
    registry.register(ToolDefinition(
        name="search_files",
        description="Search files by name, extension, date, or size inside approved user directories (default: Downloads).",
        input_schema=SearchFilesArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=20.0,
        handler=lambda args: file_intel.search(
            query=args.get("query", ""),
            location=args.get("location", "Downloads"),
            file_type=args.get("file_type"),
            sort_by=args.get("sort_by", "modified_desc"),
            min_size_bytes=args.get("min_size_bytes"),
            max_size_bytes=args.get("max_size_bytes"),
            limit=args.get("limit", 20),
        ),
    ))
    registry.register(ToolDefinition(
        name="file_search",
        description="Search files by name, extension (PDF, DOCX, XLSX, TXT, PNG, JPG), date, or size in approved folders.",
        input_schema=SearchFilesArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=20.0,
        handler=lambda args: file_intel.search(
            query=args.get("query", ""),
            location=args.get("location", "Downloads"),
            file_type=args.get("file_type"),
            sort_by=args.get("sort_by", "modified_desc"),
            min_size_bytes=args.get("min_size_bytes"),
            max_size_bytes=args.get("max_size_bytes"),
            limit=args.get("limit", 20),
        ),
    ))
    registry.register(ToolDefinition(
        name="file_metadata",
        description="Retrieve metadata (size, extension, modified date) for an approved file or folder.",
        input_schema=FilePathArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=lambda args: file_intel.get_metadata(args["path"]),
    ))
    registry.register(ToolDefinition(
        name="file_list",
        description="List contents and metadata of an approved user folder.",
        input_schema=FileListArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: folder_manager.list_contents(args["folder"], limit=args.get("limit", 40)),
    ))
    registry.register(ToolDefinition(
        name="file_open",
        description="Open an approved file using its default Windows application.",
        input_schema=FilePathArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: file_intel.open_file(args["path"]),
    ))
    registry.register(ToolDefinition(
        name="file_duplicate_search",
        description="Find duplicate files inside an approved directory using SHA-256 hashes (read-only).",
        input_schema=DuplicateSearchArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=20.0,
        handler=lambda args: file_intel.find_duplicates(
            location=args.get("location", "Pictures"),
            file_type=args.get("file_type"),
        ),
    ))
    registry.register(ToolDefinition(
        name="document_read",
        description="Read text locally from a PDF, DOCX, TXT, CSV, or XLSX file in an approved folder.",
        input_schema=DocumentReadArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=15.0,
        handler=lambda args: doc_reader.read_document(
            path=args["path"], max_chars=args.get("max_chars", 4000)
        ),
    ))
    if file_assistant is not None:
        registry.register(ToolDefinition(
            name="document_summarize",
            description="Read a local PDF/DOCX/TXT/CSV/XLSX file and produce a concise summary.",
            input_schema=DocumentReadArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=45.0,
            handler=lambda args: file_assistant.summarize_document(
                path=args["path"], max_chars=args.get("max_chars", 5000)
            ),
        ))
    registry.register(ToolDefinition(
        name="folder_create",
        description="Create a new subfolder inside an approved directory.",
        input_schema=FolderCreateArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=6.0,
        handler=lambda args: folder_manager.create_folder(args["parent"], args["name"]),
    ))
    registry.register(ToolDefinition(
        name="folder_rename",
        description="Rename an existing folder inside an approved directory (MEDIUM risk — requires user confirmation).",
        input_schema=FolderRenameArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=6.0,
        handler=lambda args: folder_manager.rename_folder(args["path"], args["new_name"]),
    ))
    registry.register(ToolDefinition(
        name="file_move",
        description="Move a file between approved directories (MEDIUM risk — requires user confirmation).",
        input_schema=FileTransferArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=10.0,
        handler=lambda args: folder_manager.move_file(
            args["source"], args["destination_folder"], overwrite=bool(args.get("overwrite", False))
        ),
    ))
    registry.register(ToolDefinition(
        name="file_copy",
        description="Copy a file between approved directories (MEDIUM risk — requires user confirmation).",
        input_schema=FileTransferArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=10.0,
        handler=lambda args: folder_manager.copy_file(
            args["source"], args["destination_folder"], overwrite=bool(args.get("overwrite", False))
        ),
    ))

    # --- Phase 5 Browser Intelligence Tools ---
    registry.register(ToolDefinition(
        name="browser_open",
        description="Open the dedicated Playwright Chromium browser (optionally at an http/https URL).",
        input_schema=BrowserOpenArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=20.0,
        handler=lambda args: browser.open(url=args.get("url")),
    ))
    registry.register(ToolDefinition(
        name="browser_search",
        description="Search the web (default engine: bing) and extract visible result titles, URLs, and snippets.",
        input_schema=BrowserSearchArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=25.0,
        handler=lambda args: search_service.search(
            query=args["query"],
            engine=args.get("engine", "bing"),
            max_results=args.get("max_results", 6),
        ),
    ))
    registry.register(ToolDefinition(
        name="browser_navigate",
        description="Navigate the active browser tab to a valid http/https URL.",
        input_schema=BrowserNavigateArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=25.0,
        handler=lambda args: browser.navigate(url=args["url"]),
    ))
    registry.register(ToolDefinition(
        name="browser_read_page",
        description="Extract visible title, headings, text, links, and tables from the active webpage.",
        input_schema=BrowserReadPageArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=12.0,
        handler=lambda args: page_reader.read_page(max_chars=args.get("max_chars", 3000)),
    ))
    registry.register(ToolDefinition(
        name="browser_click",
        description="Click a visible link or button matching text on the active webpage.",
        input_schema=BrowserClickArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=15.0,
        handler=lambda args: browser_actions.click(
            text=args["text"], role=args.get("role", "link")
        ),
    ))
    registry.register(ToolDefinition(
        name="browser_scroll",
        description="Scroll the active webpage (up, down, top, bottom).",
        input_schema=BrowserScrollArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: browser_actions.scroll(
            direction=args.get("direction", "down"), amount=args.get("amount", 600)
        ),
    ))
    registry.register(ToolDefinition(
        name="browser_switch_tab",
        description="Switch active browser tab by index or matching title/URL text.",
        input_schema=BrowserSwitchTabArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: browser.switch_tab(
            index=args.get("index"), title_contains=args.get("title_contains")
        ),
    ))
    registry.register(ToolDefinition(
        name="browser_close_tab",
        description="Close the active browser tab (or tab at index).",
        input_schema=BrowserCloseTabArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=8.0,
        handler=lambda args: browser.close_tab(index=args.get("index")),
    ))
    registry.register(ToolDefinition(
        name="browser_screenshot",
        description="Capture a screenshot of the active webpage with inline preview.",
        input_schema=BrowserScreenshotArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=12.0,
        handler=lambda args: browser.capture_screenshot(full_page=bool(args.get("full_page", False))),
    ))
    registry.register(ToolDefinition(
        name="browser_download",
        description="Download a file from an http/https URL into Downloads (MEDIUM risk — requires user confirmation).",
        input_schema=BrowserDownloadArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=30.0,
        handler=lambda args: browser_actions.download(url=args["url"]),
    ))
    if research_assistant is not None:
        registry.register(ToolDefinition(
            name="browser_research",
            description="Search the web, open top sources, compare findings, and summarize with real source URLs.",
            input_schema=BrowserResearchArgs,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            placeholder=False,
            timeout_seconds=60.0,
            handler=lambda args: research_assistant.research(
                topic=args["topic"],
                max_sources=args.get("max_sources", 3),
                engine=args.get("engine", "bing"),
            ),
        ))

    # --- Phase 8 Media & Communication Tools ---
    registry.register(ToolDefinition(
        name="media_search",
        description="Search YouTube for music or videos.",
        input_schema=MediaQueryArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=20.0,
        handler=lambda args: media_manager.search_media(args["query"], max_results=args.get("max_results", 5)),
    ))
    registry.register(ToolDefinition(
        name="media_play",
        description="Search and open a requested song or video on YouTube for playback.",
        input_schema=MediaQueryArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=25.0,
        handler=lambda args: media_manager.play_query(args["query"]),
    ))
    registry.register(ToolDefinition(
        name="media_control",
        description="Control system media playback (play, pause, resume, stop, next, volume_up, volume_down, mute).",
        input_schema=MediaControlArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda args: media_manager.control(args["action"], steps=args.get("steps", 2)),
    ))
    registry.register(ToolDefinition(
        name="media_status",
        description="Get currently opened media title, URL, and playback state.",
        input_schema=EmptyArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=4.0,
        handler=lambda _args: media_manager.get_current(),
    ))
    registry.register(ToolDefinition(
        name="whatsapp_prepare",
        description="Prepare a WhatsApp message preview without sending it.",
        input_schema=WhatsAppPrepareArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda args: whatsapp_manager.prepare_message(
            recipient=args["recipient"],
            message=args["message"],
            phone=args.get("phone"),
        ),
    ))
    registry.register(ToolDefinition(
        name="whatsapp_send_message",
        description="Open a pre-filled WhatsApp message handoff to a verified phone number (REQUIRES explicit user confirmation).",
        input_schema=WhatsAppSendArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=10.0,
        handler=lambda args: whatsapp_manager.send_approved_message(
            recipient=args["recipient"],
            phone=args["phone"],
            message=args["message"],
        ),
    ))
    registry.register(ToolDefinition(
        name="email_prepare",
        description="Prepare a validated email draft without sending it.",
        input_schema=EmailArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda args: email_manager.prepare_draft(
            to=args["to"], subject=args.get("subject", ""), body=args["body"]
        ),
    ))
    registry.register(ToolDefinition(
        name="send_email",
        description="Open a pre-filled email draft in the user's default mail client (REQUIRES explicit user confirmation).",
        input_schema=EmailArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=10.0,
        handler=lambda args: email_manager.open_approved_email(
            to=args["to"], subject=args.get("subject", ""), body=args["body"]
        ),
    ))
    registry.register(ToolDefinition(
        name="call_prepare",
        description="Prepare a phone call preview without initiating the call.",
        input_schema=CallArgs,
        risk_level=RiskLevel.LOW,
        requires_confirmation=False,
        placeholder=False,
        timeout_seconds=5.0,
        handler=lambda args: call_manager.prepare_call(args["recipient"], args["phone"]),
    ))
    registry.register(ToolDefinition(
        name="make_call",
        description="Open the Windows calling interface for an approved number (REQUIRES explicit user confirmation).",
        input_schema=CallArgs,
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
        placeholder=False,
        timeout_seconds=10.0,
        handler=lambda args: call_manager.initiate_approved_call(args["recipient"], args["phone"]),
    ))

    return registry
