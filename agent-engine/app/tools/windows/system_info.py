import os
import platform
from datetime import datetime
from typing import Dict

import psutil

from app.tools.windows.settings_manager import WindowsSettingsManager


class WindowsSystemInfo:
    """Read-only system telemetry and safe ms-settings: navigation."""

    def __init__(self) -> None:
        self._settings = WindowsSettingsManager()

    def get_metrics(self) -> Dict:
        memory = psutil.virtual_memory()
        disk_info = self.get_disk_info()
        battery_info = self.get_battery_status()
        net_connected = self._is_network_connected()

        return {
            "os": platform.platform(),
            "windows_version": platform.version(),
            "processor": platform.processor() or "Unknown CPU",
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "cpu_count": psutil.cpu_count(logical=True),
            "memory_percent": memory.percent,
            "memory_used_gb": round(memory.used / (1024**3), 2),
            "memory_total_gb": round(memory.total / (1024**3), 2),
            "disk_percent": disk_info["used_percent"],
            "disk_free_gb": disk_info["free_gb"],
            "disk_total_gb": disk_info["total_gb"],
            "battery_percent": battery_info["percent"],
            "power_plugged": battery_info["power_plugged"],
            "network_connected": net_connected,
            "local_datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_battery_status(self) -> Dict:
        battery = psutil.sensors_battery()
        if battery is None:
            return {
                "success": True,
                "verified": True,
                "available": False,
                "percent": None,
                "power_plugged": None,
                "placeholder": False,
                "note": "No battery sensor detected (desktop PC or unavailable).",
            }
        pct = round(battery.percent, 1)
        state = "charging/plugged in" if battery.power_plugged else "on battery"
        return {
            "success": True,
            "verified": True,
            "available": True,
            "percent": pct,
            "power_plugged": bool(battery.power_plugged),
            "placeholder": False,
            "note": f"Battery is at {pct}% ({state}).",
        }

    def get_disk_info(self) -> Dict:
        drive = os.environ.get("SystemDrive", "C:") + "\\"
        disk = psutil.disk_usage(drive)
        total_gb = round(disk.total / (1024**3), 2)
        used_gb = round(disk.used / (1024**3), 2)
        free_gb = round(disk.free / (1024**3), 2)
        return {
            "success": True,
            "verified": True,
            "drive": drive,
            "total_gb": total_gb,
            "used_gb": used_gb,
            "free_gb": free_gb,
            "used_percent": disk.percent,
            "placeholder": False,
            "note": f"Drive {drive} has {free_gb} GB free of {total_gb} GB ({disk.percent}% used).",
        }

    def open_settings(self, page: str) -> Dict:
        return self._settings.open_settings(page)

    @staticmethod
    def _is_network_connected() -> bool:
        try:
            stats = psutil.net_if_stats()
            return any(s.isup for name, s in stats.items() if "loopback" not in name.lower())
        except Exception:
            return False
