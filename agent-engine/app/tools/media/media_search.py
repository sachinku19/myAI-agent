from typing import Dict, List
from urllib.parse import quote_plus

from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.browser.search_engine import WebSearchService


class MediaSearchService:
    """Searches YouTube and public music/video listings without bypassing ads or DRM."""

    def __init__(self, browser: BrowserSessionManager) -> None:
        self._browser = browser
        self._search = WebSearchService(browser)

    def search_youtube(self, query: str, max_results: int = 5) -> Dict:
        clean = (query or "").strip()
        if not clean:
            return {"success": False, "verified": False, "error": "Media search query cannot be empty."}

        res = self._search.search(f"site:youtube.com {clean}", engine="duckduckgo", max_results=max_results)
        results: List[Dict] = []
        for item in res.get("results", []):
            if "youtube.com" in (item.get("url") or "") or "youtu.be" in (item.get("url") or ""):
                results.append(item)

        if not results:
            # Direct YouTube search page URL fallback (honest — never invents video IDs)
            yt_url = f"https://www.youtube.com/results?search_query={quote_plus(clean)}"
            nav = self._browser.navigate(yt_url, timeout_ms=15000)
            return {
                "success": True,
                "verified": bool(nav.get("url")),
                "query": clean,
                "url": nav.get("url"),
                "title": nav.get("title"),
                "results": [],
                "sources": [{"title": f"YouTube search: {clean}", "url": yt_url}],
                "placeholder": False,
                "note": f"Opened YouTube search results for '{clean}'.",
            }

        return {
            "success": True,
            "verified": True,
            "query": clean,
            "count": len(results),
            "results": results,
            "sources": [{"title": r["title"], "url": r["url"]} for r in results],
            "placeholder": False,
            "note": f"Found {len(results)} YouTube result(s) for '{clean}'.",
        }
