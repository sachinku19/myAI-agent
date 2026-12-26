from pathlib import Path
from typing import Dict, Optional

import pyautogui

pyautogui.FAILSAFE = True


class MouseController:
    """Controlled UI Automation element clicking and safe verification screenshots."""

    def click_ui_element(self, window_title: str, element_title: str, control_type: str = "Button") -> Dict:
        """Click an identified UI control via pywinauto UIA backend (never raw LLM coordinates)."""
        from pywinauto import Desktop

        desktop = Desktop(backend="uia")
        matches = desktop.windows(title_re=f".*{window_title}.*", visible_only=True)
        if not matches:
            return {
                "success": False,
                "verified": False,
                "error": f"No visible UIA window matching '{window_title}' found.",
            }

        target_win = matches[0]
        control = target_win.child_window(title=element_title, control_type=control_type)
        if not control.exists(timeout=2.0):
            return {
                "success": False,
                "verified": False,
                "error": f"Control '{element_title}' ({control_type}) not found in '{target_win.window_text()}'.",
            }
        control.click_input()
        return {
            "success": True,
            "verified": True,
            "window": target_win.window_text(),
            "element": element_title,
            "control_type": control_type,
            "placeholder": False,
        }

    def capture_screenshot(self, output_path: Optional[str] = None) -> Dict:
        """Capture a screenshot for verification purposes only."""
        dest = (
            Path(output_path)
            if output_path
            else Path.home() / ".nova_ai" / "screenshots" / "latest_verify.png"
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        image = pyautogui.screenshot()
        image.save(dest)
        return {
            "success": dest.is_file(),
            "verified": dest.is_file(),
            "path": str(dest),
            "size": list(image.size),
            "placeholder": False,
        }
