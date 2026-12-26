import base64
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse


class BrowserSessionManager:
    """Reusable Playwright Chromium session & multi-tab manager.

    Uses a dedicated browser context (or an explicit NOVA-owned persistent dir
    when enabled). Never accesses user Chrome passwords, cookies, or profiles.
    """

    def __init__(self, persistent_dir: Optional[Path] = None) -> None:
        self._lock = threading.Lock()
        self._persistent_dir = persistent_dir
        self._playwright = None
        self._browser = None
        self._context = None
        self._active_page = None
        self._is_headless = False

    @staticmethod
    def validate_url(url: str) -> str:
        raw = url.strip()
        if not raw:
            raise ValueError("URL cannot be empty.")
        if not raw.startswith(("http://", "https://")):
            raise ValueError("Only valid http:// or https:// URLs are permitted.")
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Invalid URL format. Expected http(s)://host.")
        return raw

    def open(self, url: Optional[str] = None, headless: bool = False, timeout_ms: int = 15000) -> Dict:
        with self._lock:
            self._is_headless = headless
            page = self._ensure_page_locked(headless=headless)
            if url:
                safe_url = self.validate_url(url)
                response = page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
                status_code = response.status if response else None
            else:
                status_code = None

            info = self._active_tab_info_locked()
            return {
                "success": True,
                "verified": True,
                "status_code": status_code,
                "headless": self._is_headless,
                **info,
                "tab_count": len(self._open_pages_locked()),
                "placeholder": False,
                "note": (
                    f"Browser open on '{info.get('title') or info.get('url') or 'blank tab'}'."
                ),
            }

    def _ensure_page_locked(self, headless: Optional[bool] = None):
        from playwright.sync_api import sync_playwright

        pages = self._open_pages_locked()
        if self._active_page is not None and not self._active_page.is_closed():
            return self._active_page
        if pages:
            self._active_page = pages[0]
            return self._active_page

        use_headless = self._is_headless if headless is None else headless
        if self._playwright is None:
            self._playwright = sync_playwright().start()

        if self._context is None:
            if self._persistent_dir is not None:
                self._persistent_dir.mkdir(parents=True, exist_ok=True)
                self._context = self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self._persistent_dir),
                    headless=use_headless,
                    viewport={"width": 1280, "height": 800},
                )
            else:
                if self._browser is None or not self._browser.is_connected():
                    self._browser = self._playwright.chromium.launch(headless=use_headless)
                self._context = self._browser.new_context(viewport={"width": 1280, "height": 800})

        self._active_page = self._context.new_page()
        return self._active_page

    def _open_pages_locked(self) -> List:
        if self._context is None:
            return []
        try:
            return [p for p in self._context.pages if not p.is_closed()]
        except Exception:
            return []

    def _active_tab_info_locked(self) -> Dict:
        pages = self._open_pages_locked()
        if not pages:
            return {"active_tab_index": None, "title": None, "url": None}
        if self._active_page is None or self._active_page.is_closed():
            self._active_page = pages[-1]
        idx = pages.index(self._active_page)
        return {
            "active_tab_index": idx,
            "title": self._safe_title(self._active_page),
            "url": self._active_page.url,
        }

    @staticmethod
    def _safe_title(page) -> str:
        try:
            return (page.title() or "").strip()
        except Exception:
            return ""

    def get_active_page(self, create_if_missing: bool = False):
        with self._lock:
            if create_if_missing:
                return self._ensure_page_locked()
            pages = self._open_pages_locked()
            if self._active_page is not None and not self._active_page.is_closed():
                return self._active_page
            if pages:
                self._active_page = pages[-1]
                return self._active_page
            return None

    def open_new_tab(self, url: Optional[str] = None, timeout_ms: int = 15000) -> Dict:
        with self._lock:
            self._ensure_page_locked()
            page = self._context.new_page()
            self._active_page = page
            if url:
                safe_url = self.validate_url(url)
                page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
            info = self._active_tab_info_locked()
            return {
                "success": True,
                "verified": True,
                **info,
                "tab_count": len(self._open_pages_locked()),
                "placeholder": False,
            }

    def navigate(self, url: str, timeout_ms: int = 15000) -> Dict:
        safe_url = self.validate_url(url)
        with self._lock:
            page = self._ensure_page_locked()
            response = page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
            status_code = response.status if response else None
            info = self._active_tab_info_locked()
            return {
                "success": True,
                "verified": bool(info.get("url")),
                "status_code": status_code,
                **info,
                "placeholder": False,
                "note": f"Navigated to '{info.get('title') or info.get('url')}' (HTTP {status_code}).",
            }

    def switch_tab(self, index: Optional[int] = None, title_contains: Optional[str] = None) -> Dict:
        with self._lock:
            pages = self._open_pages_locked()
            if not pages:
                return {"success": False, "verified": False, "error": "No browser tabs are open."}

            target = None
            if index is not None:
                if 0 <= index < len(pages):
                    target = pages[index]
                else:
                    return {
                        "success": False,
                        "verified": False,
                        "error": f"Tab index {index} out of range (0..{len(pages) - 1}).",
                    }
            elif title_contains:
                needle = title_contains.strip().lower()
                for page in pages:
                    if needle in self._safe_title(page).lower() or needle in (page.url or "").lower():
                        target = page
                        break
                if target is None:
                    return {
                        "success": False,
                        "verified": False,
                        "error": f"No open tab matches '{title_contains}'.",
                    }
            else:
                return {
                    "success": False,
                    "verified": False,
                    "error": "Provide either tab index or title_contains.",
                }

            self._active_page = target
            target.bring_to_front()
            info = self._active_tab_info_locked()
            return {
                "success": True,
                "verified": True,
                **info,
                "tab_count": len(pages),
                "placeholder": False,
                "note": f"Switched to tab {info['active_tab_index']}: '{info['title'] or info['url']}'.",
            }

    def close_tab(self, index: Optional[int] = None) -> Dict:
        with self._lock:
            pages = self._open_pages_locked()
            if not pages:
                return {"success": False, "verified": False, "error": "No browser tabs are open."}

            if index is None:
                target = self._active_page if self._active_page in pages else pages[-1]
            elif 0 <= index < len(pages):
                target = pages[index]
            else:
                return {
                    "success": False,
                    "verified": False,
                    "error": f"Tab index {index} out of range (0..{len(pages) - 1}).",
                }

            closed_title = self._safe_title(target)
            closed_url = target.url
            target.close()

            remaining = self._open_pages_locked()
            self._active_page = remaining[-1] if remaining else None
            return {
                "success": True,
                "verified": True,
                "closed_title": closed_title,
                "closed_url": closed_url,
                "tab_count": len(remaining),
                "placeholder": False,
                "note": f"Closed tab '{closed_title or closed_url}'. {len(remaining)} tab(s) remaining.",
            }

    def capture_screenshot(self, output_path: Optional[str] = None, full_page: bool = False) -> Dict:
        with self._lock:
            pages = self._open_pages_locked()
            if not pages or self._active_page is None or self._active_page.is_closed():
                return {
                    "success": False,
                    "verified": False,
                    "error": "No active browser page is open for screenshot.",
                }

            stamp = int(time.time())
            dest = (
                Path(output_path)
                if output_path
                else Path.home() / ".nova_ai" / "screenshots" / f"browser_{stamp}.png"
            )
            dest.parent.mkdir(parents=True, exist_ok=True)
            img_bytes = self._active_page.screenshot(path=str(dest), full_page=full_page)

            # Inline thumbnail preview only when reasonably sized (< 1.5 MB)
            preview_data_url = None
            if len(img_bytes) <= 1_500_000:
                preview_data_url = "data:image/png;base64," + base64.b64encode(img_bytes).decode("ascii")

            return {
                "success": dest.is_file(),
                "verified": dest.is_file(),
                "path": str(dest),
                "url": self._active_page.url,
                "title": self._safe_title(self._active_page),
                "size_bytes": len(img_bytes),
                "preview_data_url": preview_data_url,
                "placeholder": False,
                "note": f"Captured screenshot of '{self._safe_title(self._active_page) or self._active_page.url}'.",
            }

    def get_status(self) -> Dict:
        with self._lock:
            pages = self._open_pages_locked()
            tabs = []
            active_idx = None
            for idx, page in enumerate(pages):
                is_active = page == self._active_page
                if is_active:
                    active_idx = idx
                tabs.append(
                    {
                        "index": idx,
                        "title": self._safe_title(page),
                        "url": page.url,
                        "is_active": is_active,
                    }
                )
            active = tabs[active_idx] if active_idx is not None else None
            return {
                "is_open": bool(pages),
                "tab_count": len(tabs),
                "active_tab": active,
                "tabs": tabs,
            }

    def close(self) -> None:
        with self._lock:
            try:
                if self._context:
                    self._context.close()
                if self._browser:
                    self._browser.close()
                if self._playwright:
                    self._playwright.stop()
            except Exception:
                pass
            finally:
                self._active_page = None
                self._context = None
                self._browser = None
                self._playwright = None
