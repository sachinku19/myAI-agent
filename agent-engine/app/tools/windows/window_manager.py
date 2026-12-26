from typing import Dict, List, Optional

import pygetwindow as gw


class WindowsWindowManager:
    """Inspect and safely control visible Windows application windows."""

    def list_windows(self, limit: int = 40) -> Dict:
        windows: List[Dict] = []
        for win in gw.getAllWindows():
            title = (win.title or "").strip()
            if not title or not win.visible:
                continue
            windows.append(
                {
                    "title": title,
                    "is_minimized": bool(win.isMinimized),
                    "is_maximized": bool(win.isMaximized),
                    "is_active": bool(win.isActive),
                }
            )
            if len(windows) >= limit:
                break

        return {
            "success": True,
            "verified": True,
            "count": len(windows),
            "windows": windows,
            "placeholder": False,
            "note": f"Detected {len(windows)} visible window(s).",
        }

    def get_active_window(self) -> Dict:
        active = gw.getActiveWindow()
        if active is None or not (active.title or "").strip():
            return {
                "success": True,
                "verified": True,
                "title": None,
                "placeholder": False,
                "note": "No active foreground window detected.",
            }
        return {
            "success": True,
            "verified": True,
            "title": active.title.strip(),
            "is_minimized": bool(active.isMinimized),
            "is_maximized": bool(active.isMaximized),
            "placeholder": False,
            "note": f"Active window: {active.title.strip()}",
        }

    def focus_window(self, title_contains: str) -> Dict:
        needle = title_contains.strip().lower()
        target = self._find_window(needle)
        if target is None:
            return {
                "success": False,
                "verified": False,
                "error": f"No visible window matching '{title_contains}' found.",
            }
        try:
            if target.isMinimized:
                target.restore()
            target.activate()
            return {
                "success": True,
                "verified": True,
                "title": target.title.strip(),
                "placeholder": False,
                "note": f"Focused window '{target.title.strip()}'.",
            }
        except Exception as exc:
            return {"success": False, "verified": False, "error": str(exc)}

    def set_window_state(self, title_contains: str, state: str) -> Dict:
        target = self._find_window(title_contains.strip().lower())
        if target is None:
            return {
                "success": False,
                "verified": False,
                "error": f"No visible window matching '{title_contains}' found.",
            }
        try:
            if state == "minimize":
                target.minimize()
            elif state == "maximize":
                target.maximize()
            elif state == "restore":
                target.restore()
            else:
                return {"success": False, "verified": False, "error": f"Unsupported state '{state}'."}
            return {
                "success": True,
                "verified": True,
                "title": target.title.strip(),
                "state": state,
                "placeholder": False,
            }
        except Exception as exc:
            return {"success": False, "verified": False, "error": str(exc)}

    @staticmethod
    def _find_window(needle: str) -> Optional[gw.Win32Window]:
        for win in gw.getAllWindows():
            title = (win.title or "").strip().lower()
            if win.visible and needle in title:
                return win
        return None
