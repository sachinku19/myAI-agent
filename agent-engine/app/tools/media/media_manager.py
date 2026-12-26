from typing import Dict

from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.media.media_player import MediaPlayerController
from app.tools.media.media_search import MediaSearchService


class MediaManager:
    """Unified media search, playback, and status facade."""

    def __init__(self, browser: BrowserSessionManager) -> None:
        self._browser = browser
        self.search_service = MediaSearchService(browser)
        self.player = MediaPlayerController()

    def search_media(self, query: str, max_results: int = 5) -> Dict:
        return self.search_service.search_youtube(query, max_results=max_results)

    def play_query(self, query: str) -> Dict:
        search_res = self.search_service.search_youtube(query, max_results=3)
        if not search_res.get("success"):
            return search_res

        results = search_res.get("results", [])
        if results:
            first = results[0]
            nav = self._browser.navigate(first["url"], timeout_ms=15000)
            self.player.record_opened(first["title"], first["url"])
            return {
                "success": True,
                "verified": bool(nav.get("url")),
                "title": first["title"],
                "url": first["url"],
                "sources": search_res.get("sources", []),
                "state": "opened",
                "placeholder": False,
                "note": f"Opened '{first['title']}' in the browser for playback.",
            }

        # Fallback: already navigated to YouTube search results page
        self.player.record_opened(f"YouTube search: {query}", search_res.get("url", ""))
        return {
            **search_res,
            "state": "search_opened",
            "note": f"Opened YouTube search page for '{query}'. Select a video to start playback.",
        }

    def control(self, action: str, steps: int = 2) -> Dict:
        return self.player.control(action, steps=steps)

    def get_current(self) -> Dict:
        return {
            "success": True,
            "verified": True,
            **self.player.get_status(),
            "placeholder": False,
        }
