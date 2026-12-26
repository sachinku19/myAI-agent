import os
from typing import Dict

APPROVED_SETTINGS_URIS: Dict[str, str] = {
    "settings": "ms-settings:",
    "home": "ms-settings:",
    "bluetooth": "ms-settings:bluetooth",
    "display": "ms-settings:display",
    "sound": "ms-settings:sound",
    "audio": "ms-settings:sound",
    "network": "ms-settings:network",
    "wifi": "ms-settings:network-wifi",
    "wi-fi": "ms-settings:network-wifi",
    "windows_update": "ms-settings:windowsupdate",
    "update": "ms-settings:windowsupdate",
    "apps": "ms-settings:appsfeatures",
    "installed_apps": "ms-settings:appsfeatures",
    "storage": "ms-settings:storagesense",
    "personalization": "ms-settings:personalization",
}


class WindowsSettingsManager:
    """Safe ms-settings: navigation helper (no UAC bypass, no registry edits)."""

    def list_supported_pages(self):
        return sorted(set(APPROVED_SETTINGS_URIS.keys()))

    def open_settings(self, page: str) -> Dict:
        key = page.strip().lower().replace(" ", "_")
        uri = APPROVED_SETTINGS_URIS.get(key)
        if uri is None:
            allowed = ", ".join(self.list_supported_pages())
            return {
                "success": False,
                "verified": False,
                "page": page,
                "error": f"Settings page '{page}' is not approved. Allowed pages: {allowed}.",
            }

        os.startfile(uri)  # type: ignore[attr-defined]
        return {
            "success": True,
            "verified": True,
            "page": key,
            "uri": uri,
            "placeholder": False,
            "note": (
                f"Opened Windows '{key}' settings ({uri}). "
                "Any system changes or admin toggles require your manual confirmation."
            ),
        }
