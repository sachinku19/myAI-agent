from pathlib import Path
from typing import Dict

from app.tools.browser.browser_manager import BrowserSessionManager


class BrowserActionsService:
    """Safe, validated Playwright browser interactions (no arbitrary JS, no CAPTCHA bypass)."""

    def __init__(self, browser: BrowserSessionManager) -> None:
        self._browser = browser

    def click(self, text: str, role: str = "link", timeout_ms: int = 8000) -> Dict:
        page = self._browser.get_active_page(create_if_missing=False)
        if page is None:
            return {"success": False, "verified": False, "error": "No active browser page is open."}

        clean_text = text.strip()
        if not clean_text:
            return {"success": False, "verified": False, "error": "Target text cannot be empty."}

        safe_role = role.strip().lower()
        if safe_role not in ("link", "button"):
            safe_role = "link"

        locator = page.get_by_role(safe_role, name=clean_text, exact=False).first
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            locator.click(timeout=timeout_ms)
            page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception as exc:
            return {
                "success": False,
                "verified": False,
                "error": f"Could not click {safe_role} matching '{clean_text}': {exc}",
            }

        return {
            "success": True,
            "verified": True,
            "clicked": clean_text,
            "role": safe_role,
            "url": page.url,
            "title": (page.title() or "").strip(),
            "placeholder": False,
            "note": f"Clicked {safe_role} '{clean_text}'. Current page: {page.title() or page.url}.",
        }

    def scroll(self, direction: str = "down", amount: int = 600) -> Dict:
        page = self._browser.get_active_page(create_if_missing=False)
        if page is None:
            return {"success": False, "verified": False, "error": "No active browser page is open."}

        dir_key = direction.strip().lower()
        px = max(100, min(amount, 2500))
        if dir_key == "top":
            page.evaluate("() => window.scrollTo(0, 0)")
        elif dir_key == "bottom":
            page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
        elif dir_key == "up":
            page.evaluate("(dy) => window.scrollBy(0, -dy)", px)
        else:
            page.evaluate("(dy) => window.scrollBy(0, dy)", px)
            dir_key = "down"

        scroll_y = page.evaluate("() => Math.round(window.scrollY)")
        return {
            "success": True,
            "verified": True,
            "direction": dir_key,
            "scroll_y": scroll_y,
            "url": page.url,
            "placeholder": False,
            "note": f"Scrolled {dir_key} (scrollY={scroll_y}).",
        }

    def download(self, url: str, timeout_ms: int = 20000) -> Dict:
        safe_url = self._browser.validate_url(url)
        page = self._browser.get_active_page(create_if_missing=True)
        downloads_dir = Path.home() / "Downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)

        try:
            with page.expect_download(timeout=timeout_ms) as download_info:
                try:
                    page.goto(safe_url, timeout=timeout_ms)
                except Exception:
                    # Direct file downloads often abort navigation — expected in Playwright.
                    pass
            dl = download_info.value
            suggested = Path(dl.suggested_filename).name
            dest = downloads_dir / suggested
            if dest.exists():
                dest = downloads_dir / f"{dest.stem}_nova{dest.suffix}"
            dl.save_as(str(dest))
            verified = dest.is_file()
            return {
                "success": verified,
                "verified": verified,
                "path": str(dest),
                "filename": dest.name,
                "source_url": safe_url,
                "placeholder": False,
                "note": f"Downloaded '{dest.name}' to Downloads.",
            }
        except Exception as exc:
            return {
                "success": False,
                "verified": False,
                "source_url": safe_url,
                "error": f"Download failed: {exc}",
            }
