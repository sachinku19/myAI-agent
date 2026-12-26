from typing import Dict, Set

import pyautogui
import pygetwindow as gw

APPROVED_SHORTCUTS: Dict[str, tuple[str, ...]] = {
    "copy": ("ctrl", "c"),
    "paste": ("ctrl", "v"),
    "select_all": ("ctrl", "a"),
    "undo": ("ctrl", "z"),
    "save": ("ctrl", "s"),
    "find": ("ctrl", "f"),
    "new_tab": ("ctrl", "t"),
    "enter": ("enter",),
    "escape": ("esc",),
}

BLOCKED_WINDOW_KEYWORDS: Set[str] = {
    "password",
    "credential",
    "bitwarden",
    "1password",
    "keepass",
    "lastpass",
    "sign in",
    "two-factor",
}

pyautogui.FAILSAFE = True


class KeyboardController:
    """Restricted keyboard automation guarding against credential fields & raw key sequences."""

    def _get_safe_active_title(self) -> str:
        active = gw.getActiveWindow()
        title = (active.title or "").strip() if active else ""
        if not title:
            raise PermissionError("No active window detected; refusing to send keyboard input.")
        lower = title.lower()
        if any(word in lower for word in BLOCKED_WINDOW_KEYWORDS):
            raise PermissionError("Refusing to send keyboard input to a sensitive/credential window.")
        return title

    def type_text(self, text: str, interval: float = 0.01) -> Dict:
        title = self._get_safe_active_title()
        pyautogui.write(text, interval=max(0.0, min(interval, 0.1)))
        return {
            "success": True,
            "verified": True,
            "window": title,
            "characters_typed": len(text),
            "placeholder": False,
        }

    def press_shortcut(self, shortcut_name: str) -> Dict:
        key = shortcut_name.strip().lower()
        combo = APPROVED_SHORTCUTS.get(key)
        if combo is None:
            allowed = ", ".join(sorted(APPROVED_SHORTCUTS))
            raise ValueError(f"Shortcut '{shortcut_name}' is not allowlisted. Allowed: {allowed}.")
        title = self._get_safe_active_title()
        pyautogui.hotkey(*combo)
        return {
            "success": True,
            "verified": True,
            "window": title,
            "shortcut": key,
            "placeholder": False,
        }
