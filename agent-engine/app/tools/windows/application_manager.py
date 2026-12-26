import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import psutil

CRITICAL_SYSTEM_PROCESSES = {
    "system",
    "idle",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
    "taskmgr.exe",
    "sihost.exe",
    "fontdrvhost.exe",
}


@dataclass(frozen=True)
class ApprovedApp:
    key: str
    display_name: str
    aliases: Tuple[str, ...]
    process_names: Tuple[str, ...]
    candidate_paths: Tuple[str, ...]
    uri_scheme: Optional[str] = None
    allow_close: bool = True


def _expand(paths: List[str]) -> Tuple[str, ...]:
    return tuple(os.path.expandvars(p) for p in paths)


APPROVED_APPS: Dict[str, ApprovedApp] = {
    "chrome": ApprovedApp(
        key="chrome",
        display_name="Google Chrome",
        aliases=("chrome", "google chrome", "browser"),
        process_names=("chrome.exe",),
        candidate_paths=_expand([
            r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
            r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
        ]),
    ),
    "edge": ApprovedApp(
        key="edge",
        display_name="Microsoft Edge",
        aliases=("edge", "microsoft edge", "msedge"),
        process_names=("msedge.exe",),
        candidate_paths=_expand([
            r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
            r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
        ]),
    ),
    "notepad": ApprovedApp(
        key="notepad",
        display_name="Notepad",
        aliases=("notepad", "note pad", "text editor"),
        process_names=("notepad.exe",),
        candidate_paths=_expand([r"%SystemRoot%\System32\notepad.exe"]),
    ),
    "calculator": ApprovedApp(
        key="calculator",
        display_name="Calculator",
        aliases=("calculator", "calc"),
        process_names=("calculatorapp.exe", "calculator.exe", "win32calc.exe"),
        candidate_paths=_expand([r"%SystemRoot%\System32\calc.exe"]),
    ),
    "explorer": ApprovedApp(
        key="explorer",
        display_name="File Explorer",
        aliases=("file explorer", "explorer", "windows explorer", "files"),
        process_names=("explorer.exe",),
        candidate_paths=_expand([r"%SystemRoot%\explorer.exe"]),
        allow_close=False,  # Protecting Windows shell process
    ),
    "vscode": ApprovedApp(
        key="vscode",
        display_name="Visual Studio Code",
        aliases=("vs code", "vscode", "visual studio code", "code"),
        process_names=("code.exe",),
        candidate_paths=_expand([
            r"%LocalAppData%\Programs\Microsoft VS Code\Code.exe",
            r"%ProgramFiles%\Microsoft VS Code\Code.exe",
        ]),
    ),
    "whatsapp": ApprovedApp(
        key="whatsapp",
        display_name="WhatsApp Desktop",
        aliases=("whatsapp", "whatsapp desktop"),
        process_names=("whatsapp.exe", "whatsapp.root.exe"),
        candidate_paths=_expand([
            r"%LocalAppData%\WhatsApp\WhatsApp.exe",
        ]),
        uri_scheme="whatsapp:",
    ),
}


class WindowsApplicationManager:
    """Safe allowlisted launcher, detector, and graceful closer for Windows apps."""

    def resolve_app(self, query: str) -> Optional[ApprovedApp]:
        normalized = query.strip().lower()
        if not normalized:
            return None
        if normalized in APPROVED_APPS:
            return APPROVED_APPS[normalized]
        for app in APPROVED_APPS.values():
            if normalized == app.display_name.lower() or normalized in app.aliases:
                return app
        return None

    def find_executable(self, app: ApprovedApp) -> Optional[str]:
        for path in app.candidate_paths:
            if path and os.path.isfile(path):
                return path
        for proc_name in app.process_names:
            found = shutil.which(proc_name)
            if found and os.path.isfile(found):
                return found
        return None

    def list_running_pids(self, app: ApprovedApp) -> List[int]:
        targets = {name.lower() for name in app.process_names}
        pids: List[int] = []
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = (proc.info.get("name") or "").lower()
                if name in targets:
                    pids.append(proc.info["pid"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return pids

    def _is_whatsapp_installed(self) -> bool:
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-AppxPackage -Name '*WhatsApp*').Count",
                ],
                capture_output=True,
                text=True,
                timeout=4,
            )
            return proc.stdout.strip().isdigit() and int(proc.stdout.strip()) > 0
        except Exception:
            return False

    def open_application(self, name: str, verify_timeout: float = 5.0) -> Dict:
        app = self.resolve_app(name)
        if app is None:
            approved = ", ".join(sorted(a.display_name for a in APPROVED_APPS.values()))
            return {
                "success": False,
                "verified": False,
                "application": name,
                "error": f"Application '{name}' is not in the approved allowlist ({approved}).",
            }

        already_running = self.list_running_pids(app)
        exe_path = self.find_executable(app)

        launched_via = None
        if exe_path:
            subprocess.Popen(
                [exe_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
            launched_via = exe_path
        elif app.key == "whatsapp" and app.uri_scheme and self._is_whatsapp_installed():
            os.startfile(app.uri_scheme)  # type: ignore[attr-defined]
            launched_via = app.uri_scheme
        else:
            return {
                "success": False,
                "verified": False,
                "application": app.display_name,
                "error": f"{app.display_name} does not appear to be installed on this computer.",
            }

        # Verify process started (or already running for single-instance/explorer apps)
        deadline = time.monotonic() + verify_timeout
        current_pids = self.list_running_pids(app)
        while time.monotonic() < deadline and not current_pids:
            time.sleep(0.25)
            current_pids = self.list_running_pids(app)

        verified = bool(current_pids) or app.key == "explorer"
        return {
            "success": verified,
            "verified": verified,
            "application": app.display_name,
            "app_key": app.key,
            "launched_via": launched_via,
            "running_pids": current_pids,
            "already_running": bool(already_running),
            "placeholder": False,
            "note": (
                f"Launched and verified {app.display_name} ({len(current_pids)} process(es) active)."
                if verified
                else f"Launch requested for {app.display_name}, but no running process was detected."
            ),
        }

    def close_application(
        self,
        name: str,
        force: bool = False,
        verify_timeout: float = 5.0,
    ) -> Dict:
        app = self.resolve_app(name)
        if app is None:
            return {
                "success": False,
                "verified": False,
                "application": name,
                "error": f"Application '{name}' is not in the approved allowlist.",
            }

        if not app.allow_close:
            return {
                "success": False,
                "verified": False,
                "application": app.display_name,
                "error": f"{app.display_name} is protected and cannot be closed by NOVA AI.",
            }

        for proc_name in app.process_names:
            if proc_name.lower() in CRITICAL_SYSTEM_PROCESSES:
                return {
                    "success": False,
                    "verified": False,
                    "application": app.display_name,
                    "error": f"Protected system process '{proc_name}' cannot be terminated.",
                }

        pids = self.list_running_pids(app)
        if not pids:
            return {
                "success": True,
                "verified": True,
                "application": app.display_name,
                "closed_pids": [],
                "placeholder": False,
                "note": f"{app.display_name} is not currently running.",
            }

        # Step 1: Try graceful WM_CLOSE via win32gui
        self._send_graceful_close(set(pids))

        deadline = time.monotonic() + min(verify_timeout, 3.0)
        remaining = self.list_running_pids(app)
        while time.monotonic() < deadline and remaining:
            time.sleep(0.25)
            remaining = self.list_running_pids(app)

        # Step 2: Only terminate if explicitly forced or graceful close didn't exit cleanly
        # Note: force is still restricted strictly to approved allowlisted non-system apps.
        if remaining and force:
            for pid in remaining:
                try:
                    psutil.Process(pid).terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            time.sleep(0.6)
            remaining = self.list_running_pids(app)

        closed = [pid for pid in pids if pid not in remaining]
        verified = len(remaining) == 0
        return {
            "success": verified,
            "verified": verified,
            "application": app.display_name,
            "closed_pids": closed,
            "remaining_pids": remaining,
            "force_used": force,
            "placeholder": False,
            "note": (
                f"Closed and verified {app.display_name}."
                if verified
                else f"Graceful close requested for {app.display_name}, but {len(remaining)} process(es) are still open (possible unsaved changes dialog)."
            ),
        }

    @staticmethod
    def _send_graceful_close(target_pids: set[int]) -> None:
        try:
            import win32con
            import win32gui
            import win32process

            def callback(hwnd, _ctx):
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid in target_pids:
                    win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                return True

            win32gui.EnumWindows(callback, None)
        except Exception:
            # Fallback to soft terminate on processes if win32gui is unavailable
            for pid in target_pids:
                try:
                    psutil.Process(pid).terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
