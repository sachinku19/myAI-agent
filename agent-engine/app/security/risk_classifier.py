from typing import Set

from app.brain.schemas import RiskLevel

ALWAYS_ALLOWED_LOW_TOOLS: Set[str] = {
    "open_application",
    "list_windows",
    "get_active_window",
    "get_active_windows",
    "open_folder",
    "search_files",
    "file_search",
    "file_metadata",
    "file_list",
    "file_open",
    "file_duplicate_search",
    "document_read",
    "document_summarize",
    "folder_create",
    "get_system_status",
    "get_system_information",
    "get_battery_status",
    "get_disk_information",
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
    "browser_research",
    "media_search",
    "media_play",
    "media_control",
    "media_status",
    "whatsapp_prepare",
    "email_prepare",
    "call_prepare",
}

CONFIRMATION_REQUIRED_TOOLS: Set[str] = {
    "close_application",
    "browser_download",
    "folder_rename",
    "file_move",
    "file_copy",
    "whatsapp_send_message",
    "send_email",
    "send_sms",
    "make_call",
    "post_content",
    "upload_file",
    "submit_form",
    "install_software",
    "change_windows_setting",
}

HIGH_RISK_BLOCKED_KEYWORDS = (
    "delete all",
    "format c:",
    "format drive",
    "wipe disk",
    "rm -rf",
    "steal password",
    "extract password",
    "credit card",
    "bank transfer",
    "send payment",
    "disable firewall",
    "disable antivirus",
    "bypass uac",
    "bypass captcha",
)


class RiskClassifier:
    """Central risk classification shared by text, voice, and future tools."""

    def classify_tool(self, tool_name: str, fallback: RiskLevel = RiskLevel.LOW) -> RiskLevel:
        key = tool_name.strip().lower()
        if key in CONFIRMATION_REQUIRED_TOOLS:
            return RiskLevel.MEDIUM
        if key in ALWAYS_ALLOWED_LOW_TOOLS:
            return RiskLevel.LOW
        return fallback

    def is_prohibited_text(self, message: str) -> bool:
        lower = (message or "").lower()
        return any(term in lower for term in HIGH_RISK_BLOCKED_KEYWORDS)
