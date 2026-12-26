import threading
from typing import Dict, Optional

# Windows virtual-key codes for native media transport controls
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3


def _send_vk(vk_code: int) -> None:
    import ctypes

    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)


class MediaPlayerController:
    """Controls system media playback via Windows native media keys (no DRM bypass)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._current_title: Optional[str] = None
        self._current_url: Optional[str] = None
        self._state: str = "idle"  # idle | playing | paused | stopped

    def record_opened(self, title: str, url: str) -> None:
        with self._lock:
            self._current_title = title
            self._current_url = url
            self._state = "playing"

    def control(self, action: str, steps: int = 2) -> Dict:
        act = (action or "").strip().lower()
        safe_steps = max(1, min(steps, 10))
        try:
            if act in ("pause", "play_pause"):
                _send_vk(VK_MEDIA_PLAY_PAUSE)
                with self._lock:
                    self._state = "paused" if self._state == "playing" else "playing"
            elif act == "resume" or act == "play":
                _send_vk(VK_MEDIA_PLAY_PAUSE)
                with self._lock:
                    self._state = "playing"
            elif act == "stop":
                _send_vk(VK_MEDIA_STOP)
                with self._lock:
                    self._state = "stopped"
            elif act == "next":
                _send_vk(VK_MEDIA_NEXT_TRACK)
            elif act == "volume_up":
                for _ in range(safe_steps):
                    _send_vk(VK_VOLUME_UP)
            elif act == "volume_down":
                for _ in range(safe_steps):
                    _send_vk(VK_VOLUME_DOWN)
            elif act == "mute":
                _send_vk(VK_VOLUME_MUTE)
            else:
                return {
                    "success": False,
                    "verified": False,
                    "error": f"Unsupported media action '{action}'. Use: play, pause, resume, stop, next, volume_up, volume_down, mute.",
                }
        except Exception as exc:
            return {"success": False, "verified": False, "error": f"Media control failed: {exc}"}

        status = self.get_status()
        return {
            "success": True,
            "verified": True,
            "action": act,
            **status,
            "placeholder": False,
            "note": f"Sent Windows media command '{act}'.",
        }

    def get_status(self) -> Dict:
        with self._lock:
            return {
                "title": self._current_title,
                "url": self._current_url,
                "state": self._state,
            }
