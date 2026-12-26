import re
from datetime import datetime
from typing import Optional, Tuple

from app.brain.schemas import IntentType, ParsedIntent, PlannedStep, RiskLevel, TaskPlan

_APP_MAP = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "edge",
    "microsoft edge": "edge",
    "notepad": "notepad",
    "calculator": "calculator",
    "calc": "calculator",
    "vs code": "vscode",
    "vscode": "vscode",
    "file explorer": "explorer",
    "explorer": "explorer",
    "whatsapp": "whatsapp",
}

_FOLDER_MAP = {
    "downloads": "Downloads",
    "my downloads": "Downloads",
    "documents": "Documents",
    "my documents": "Documents",
    "desktop": "Desktop",
    "pictures": "Pictures",
    "music": "Music",
    "videos": "Videos",
}

_SETTINGS_MAP = {
    "bluetooth": "bluetooth",
    "display": "display",
    "sound": "sound",
    "audio": "sound",
    "wifi": "wifi",
    "wi-fi": "wifi",
    "network": "network",
    "storage": "storage",
    "update": "windows_update",
    "windows update": "windows_update",
    "personalization": "personalization",
    "settings": "settings",
}


class FastPathRouter:
    """Instant (<5ms) deterministic matcher for common single-step commands.

    All returned plans STILL pass through the central PermissionPolicy,
    ConfirmationManager, ToolRegistry, PlanExecutor, and AuditLogger.
    Complex, multi-step, or ambiguous commands return None and go to the LLM.
    """

    def match(self, raw_message: str) -> Optional[Tuple[ParsedIntent, TaskPlan, str]]:
        text = re.sub(r"[.,!?]+$", "", (raw_message or "").strip()).strip()
        low = text.lower()
        # Strip optional wake word
        for prefix in ("nova ", "hey nova ", "ok nova "):
            if low.startswith(prefix):
                low = low[len(prefix):].strip()
                break

        # Skip multi-step utterances so the LLM plans them accurately
        if " and " in low or " then " in low:
            return None

        if low in ("hello", "hi", "hey", "hello nova", "good morning", "good evening"):
            intent = ParsedIntent(
                intent=IntentType.GENERAL_QUESTION,
                confidence=1.0,
                summary="Greeting",
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(intent=IntentType.GENERAL_QUESTION, steps=[], risk_level=RiskLevel.LOW)
            return intent, plan, "Online and ready. How can I assist you?"

        if low in ("what time is it", "current time", "tell me the time", "time"):
            now_str = datetime.now().strftime("%I:%M %p")
            intent = ParsedIntent(
                intent=IntentType.SYSTEM_INFORMATION,
                confidence=1.0,
                summary="Current time",
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(intent=IntentType.SYSTEM_INFORMATION, steps=[], risk_level=RiskLevel.LOW)
            return intent, plan, f"It is currently {now_str}."

        if low in ("list windows", "list open windows", "show active windows", "show my active windows"):
            intent = ParsedIntent(
                intent=IntentType.SYSTEM_INFORMATION,
                confidence=1.0,
                summary="List visible Windows applications",
                required_tools=["list_windows"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.SYSTEM_INFORMATION,
                steps=[PlannedStep(step_number=1, tool="list_windows", arguments={"limit": 20}, description="List visible windows")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, "Listing your visible Windows applications."

        if low in ("system status", "show system status", "tell me the current system status", "show my system status"):
            intent = ParsedIntent(
                intent=IntentType.SYSTEM_INFORMATION,
                confidence=1.0,
                summary="Read system and database status",
                required_tools=["get_system_status"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.SYSTEM_INFORMATION,
                steps=[PlannedStep(step_number=1, tool="get_system_status", arguments={}, description="Read live system status")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, "Checking your system status."

        if low in ("pause", "pause video", "pause the video", "pause music"):
            return self._media_action("pause", "Pausing playback.")
        if low in ("resume", "resume playback", "resume music", "continue playing"):
            return self._media_action("resume", "Resuming playback.")
        if low in ("stop music", "stop playing", "stop playback"):
            return self._media_action("stop", "Stopping playback.")
        if low in ("next track", "next song", "skip"):
            return self._media_action("next", "Skipping to the next track.")

        # Instant browser search / YouTube play / common shortcuts
        m_search = re.match(r"^(?:search(?: for| google for| the web for)?|google)\s+(.+)$", low)
        if m_search:
            q = m_search.group(1).strip()
            intent = ParsedIntent(
                intent=IntentType.BROWSER_SEARCH,
                confidence=0.98,
                summary=f"Search for {q}",
                target=q,
                required_tools=["browser_search"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.BROWSER_SEARCH,
                steps=[PlannedStep(step_number=1, tool="browser_search", arguments={"query": q, "engine": "bing"}, description=f"Search for {q}")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, f"Searching for {q}."

        m_play = re.match(r"^play\s+(.+)$", low)
        if m_play:
            q = m_play.group(1).strip()
            intent = ParsedIntent(
                intent=IntentType.BROWSER_SEARCH,
                confidence=0.98,
                summary=f"Play {q}",
                target=q,
                required_tools=["media_play"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.BROWSER_SEARCH,
                steps=[PlannedStep(step_number=1, tool="media_play", arguments={"query": q}, description=f"Play {q}")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, f"Opening {q} for playback."

        if "latest pdf" in low or ("pdf" in low and "downloads" in low):
            intent = ParsedIntent(
                intent=IntentType.SEARCH_FILES,
                confidence=0.98,
                summary="Find latest PDF in Downloads",
                target="Downloads",
                required_tools=["search_files"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.SEARCH_FILES,
                steps=[PlannedStep(step_number=1, tool="search_files", arguments={"query": "", "location": "Downloads", "file_type": ".pdf", "sort_by": "modified_desc"}, description="Find latest PDF in Downloads")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, "Finding the latest PDF in your Downloads folder."

        if low in ("take a screenshot", "screenshot", "capture screenshot"):
            intent = ParsedIntent(
                intent=IntentType.SYSTEM_INFORMATION,
                confidence=0.98,
                summary="Capture browser screenshot",
                required_tools=["browser_screenshot"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.SYSTEM_INFORMATION,
                steps=[PlannedStep(step_number=1, tool="browser_screenshot", arguments={"full_page": False}, description="Capture screenshot")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, "Capturing a screenshot."

        if low in ("open youtube", "launch youtube"):
            intent = ParsedIntent(
                intent=IntentType.OPEN_APPLICATION,
                confidence=0.98,
                summary="Open YouTube",
                target="https://www.youtube.com",
                required_tools=["browser_open"],
                risk_level=RiskLevel.LOW,
            )
            plan = TaskPlan(
                intent=IntentType.OPEN_APPLICATION,
                steps=[PlannedStep(step_number=1, tool="browser_open", arguments={"url": "https://www.youtube.com"}, description="Open YouTube")],
                risk_level=RiskLevel.LOW,
            )
            return intent, plan, "Opening YouTube."

        # Open <app / folder / settings>
        m_open = re.match(r"^open\s+(?:the\s+|my\s+)?(.+?)(?:\s+folder|\s+settings)?$", low)
        if m_open:
            target = m_open.group(1).strip()
            if target in _APP_MAP and "settings" not in low:
                app_key = _APP_MAP[target]
                intent = ParsedIntent(
                    intent=IntentType.OPEN_APPLICATION,
                    confidence=0.99,
                    summary=f"Open {target}",
                    application=app_key,
                    required_tools=["open_application"],
                    risk_level=RiskLevel.LOW,
                )
                plan = TaskPlan(
                    intent=IntentType.OPEN_APPLICATION,
                    steps=[PlannedStep(step_number=1, tool="open_application", arguments={"application": app_key}, description=f"Open {target}")],
                    risk_level=RiskLevel.LOW,
                )
                return intent, plan, f"Opening {target}."
            if target in _FOLDER_MAP:
                folder = _FOLDER_MAP[target]
                intent = ParsedIntent(
                    intent=IntentType.OPEN_FOLDER,
                    confidence=0.99,
                    summary=f"Open {folder} folder",
                    target=folder,
                    required_tools=["open_folder"],
                    risk_level=RiskLevel.LOW,
                )
                plan = TaskPlan(
                    intent=IntentType.OPEN_FOLDER,
                    steps=[PlannedStep(step_number=1, tool="open_folder", arguments={"folder": folder}, description=f"Open {folder}")],
                    risk_level=RiskLevel.LOW,
                )
                return intent, plan, f"Opening your {folder} folder."
            if target in _SETTINGS_MAP and ("settings" in low or target in ("bluetooth", "display", "wifi", "wi-fi", "windows update")):
                page = _SETTINGS_MAP[target]
                intent = ParsedIntent(
                    intent=IntentType.SYSTEM_SETTINGS,
                    confidence=0.99,
                    summary=f"Open {page} settings",
                    target=page,
                    required_tools=["open_windows_settings"],
                    risk_level=RiskLevel.LOW,
                )
                plan = TaskPlan(
                    intent=IntentType.SYSTEM_SETTINGS,
                    steps=[PlannedStep(step_number=1, tool="open_windows_settings", arguments={"page": page}, description=f"Open {page} settings")],
                    risk_level=RiskLevel.LOW,
                )
                return intent, plan, f"Opening {page} settings."

        # Close <app> (still MEDIUM risk -> confirmation enforced by PermissionPolicy!)
        m_close = re.match(r"^close\s+(?:the\s+)?(.+)$", low)
        if m_close:
            target = m_close.group(1).strip()
            if target in _APP_MAP:
                app_key = _APP_MAP[target]
                intent = ParsedIntent(
                    intent=IntentType.CLOSE_APPLICATION,
                    confidence=0.99,
                    summary=f"Close {target}",
                    application=app_key,
                    required_tools=["close_application"],
                    risk_level=RiskLevel.MEDIUM,
                    requires_confirmation=True,
                )
                plan = TaskPlan(
                    intent=IntentType.CLOSE_APPLICATION,
                    steps=[PlannedStep(step_number=1, tool="close_application", arguments={"application": app_key}, description=f"Close {target}", risk_level=RiskLevel.MEDIUM, requires_confirmation=True)],
                    risk_level=RiskLevel.MEDIUM,
                    requires_confirmation=True,
                )
                return intent, plan, f"Closing {target} requires your confirmation."

        return None

    @staticmethod
    def _media_action(action: str, msg: str) -> Tuple[ParsedIntent, TaskPlan, str]:
        intent = ParsedIntent(
            intent=IntentType.SYSTEM_INFORMATION,
            confidence=0.99,
            summary=f"Media {action}",
            required_tools=["media_control"],
            risk_level=RiskLevel.LOW,
        )
        plan = TaskPlan(
            intent=IntentType.SYSTEM_INFORMATION,
            steps=[PlannedStep(step_number=1, tool="media_control", arguments={"action": action}, description=f"Media {action}")],
            risk_level=RiskLevel.LOW,
        )
        return intent, plan, msg
