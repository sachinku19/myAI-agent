import threading
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import quote_plus, urlparse

SEARCH_ENGINES = {
    "google": "https://www.google.com/search?q={q}",
    "bing": "https://www.bing.com/search?q={q}",
}


class PlaywrightBrowserService:
    """Dedicated safe Playwright Chromium automation service.

    Uses a dedicated fresh browser context (no user cookies, no saved passwords,
    no CAPTCHA bypassing).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._last_url: Optional[str] = None
        self._last_title: Optional[str] = None

    def _ensure_page(self):
        from playwright.sync_api import sync_playwright

        if self._page is not None and not self._page.is_closed():
            return self._page

        if self._playwright is None:
            self._playwright = sync_playwright().start()
        if self._browser is None or not self._browser.is_connected():
            self._browser = self._playwright.chromium.launch(headless=False)
        if self._context is None:
            self._context = self._browser.new_context(viewport={"width": 1280, "height": 800})
        self._page = self._context.new_page()
        return self._page

    @staticmethod
    def _validate_url(url: str) -> str:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Only valid http:// or https:// URLs are permitted.")
        return url.strip()

    def navigate(self, url: str, timeout_ms: int = 15000) -> Dict:
        safe_url = self._validate_url(url)
        with self._lock:
            page = self._ensure_page()
            response = page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
            title = page.title()
            final_url = page.url
            status_code = response.status if response else None

            self._last_url = final_url
            self._last_title = title

            return {
                "success": True,
                "verified": bool(final_url),
                "url": final_url,
                "title": title,
                "status_code": status_code,
                "placeholder": False,
                "note": f"Navigated to '{title or final_url}' (HTTP {status_code}).",
            }

    def search(self, query: str, engine: str = "google", timeout_ms: int = 15000) -> Dict:
        template = SEARCH_ENGINES.get(engine.strip().lower(), SEARCH_ENGINES["google"])
        search_url = template.format(q=quote_plus(query.strip()))
        result = self.navigate(search_url, timeout_ms=timeout_ms)
        result["query"] = query.strip()
        result["engine"] = engine.strip().lower() if engine.strip().lower() in SEARCH_ENGINES else "google"
        return result

    def read_visible_page(self, max_chars: int = 2500) -> Dict:
        with self._lock:
            if self._page is None or self._page.is_closed():
                return {
                    "success": False,
                    "verified": False,
                    "error": "No active browser page is open yet. Run navigate_browser or browser_search first.",
                }
            text = self._page.inner_text("body")
            normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip())
            excerpt = normalized[: max(100, min(max_chars, 6000))]
            return {
                "success": True,
                "verified": True,
                "url": self._page.url,
                "title": self._page.title(),
                "text_length": len(normalized),
                "truncated": len(normalized) > len(excerpt),
                "text": excerpt,
                "placeholder": False,
                "note": f"Read {len(excerpt)} character(s) of visible text from '{self._page.title()}'.",
            }

    def screenshot(self, output_path: Optional[str] = None) -> Dict:
        with self._lock:
            if self._page is None or self._page.is_closed():
                return {
                    "success": False,
                    "verified": False,
                    "error": "No active browser page is open for screenshot.",
                }
            dest = (
                Path(output_path)
                if output_path
                else Path.home() / ".nova_ai" / "screenshots" / "browser_latest.png"
            )
            dest.parent.mkdir(parents=True, exist_ok=True)
            self._page.screenshot(path=str(dest))
            return {
                "success": dest.is_file(),
                "verified": dest.is_file(),
                "path": str(dest),
                "url": self._page.url,
                "placeholder": False,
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
            finally:
                self._page = None
                self._context = None
                self._browser = None
                self._playwright = None
