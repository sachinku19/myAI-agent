from typing import Dict, List
from urllib.parse import quote_plus

from app.tools.browser.browser_manager import BrowserSessionManager

SEARCH_TEMPLATES = {
    "bing": "https://www.bing.com/search?q={q}",
    "google": "https://www.google.com/search?q={q}",
    "duckduckgo": "https://duckduckgo.com/?q={q}",
}


class WebSearchService:
    """Performs web searches via Playwright and extracts real visible search results."""

    def __init__(self, browser: BrowserSessionManager) -> None:
        self._browser = browser

    def search(
        self,
        query: str,
        engine: str = "bing",
        max_results: int = 8,
        timeout_ms: int = 15000,
    ) -> Dict:
        clean_query = query.strip()
        if not clean_query:
            return {"success": False, "verified": False, "error": "Search query cannot be empty."}

        engine_key = engine.strip().lower()
        if engine_key not in SEARCH_TEMPLATES:
            engine_key = "bing"

        search_url = SEARCH_TEMPLATES[engine_key].format(q=quote_plus(clean_query))
        nav = self._browser.navigate(search_url, timeout_ms=timeout_ms)
        page = self._browser.get_active_page()
        if page is None:
            return {"success": False, "verified": False, "error": "Browser page unavailable after navigation."}

        current_url = page.url or ""
        if "/sorry/index" in current_url or "captcha" in (page.title() or "").lower():
            return {
                "success": False,
                "verified": False,
                "engine": engine_key,
                "query": clean_query,
                "url": current_url,
                "results": [],
                "error": (
                    f"{engine_key.title()} displayed a bot/CAPTCHA check. "
                    "NOVA does not bypass CAPTCHAs. Try engine='duckduckgo' or 'bing'."
                ),
            }

        # Wait briefly for dynamically rendered result cards after domcontentloaded
        selector_by_engine = {
            "bing": "li.b_algo h2 a[href]",
            "duckduckgo": 'article[data-testid="result"] a[data-testid="result-title-a"]',
            "google": "h3",
        }
        sel = selector_by_engine.get(engine_key)
        if sel:
            try:
                page.wait_for_selector(sel, timeout=4500)
            except Exception:
                pass

        results = self._extract_results(page, engine_key, max_results=max(1, min(max_results, 15)))

        # If Bing returned 0 visible results, automatically fall back to DuckDuckGo (clean direct URLs)
        if not results and engine_key == "bing":
            return self.search(
                query=clean_query,
                engine="duckduckgo",
                max_results=max_results,
                timeout_ms=timeout_ms,
            )
        return {
            "success": True,
            "verified": True,
            "engine": engine_key,
            "query": clean_query,
            "url": current_url,
            "title": nav.get("title"),
            "status_code": nav.get("status_code"),
            "count": len(results),
            "results": results,
            "sources": [{"title": r["title"], "url": r["url"]} for r in results],
            "placeholder": False,
            "note": (
                f"Found {len(results)} visible search result(s) for '{clean_query}' on {engine_key.title()}."
                if results
                else f"Navigated to {engine_key.title()} search for '{clean_query}'."
            ),
        }

    @staticmethod
    def _extract_results(page, engine_key: str, max_results: int) -> List[Dict]:
        if engine_key == "bing":
            return page.evaluate(
                """(limit) => {
                    const items = [];
                    const seen = new Set();
                    for (const li of document.querySelectorAll('li.b_algo')) {
                        const a = li.querySelector('h2 a[href]');
                        if (!a) continue;
                        const href = a.href || '';
                        const title = (a.innerText || '').trim();
                        if (!href.startsWith('http') || !title || seen.has(href)) continue;
                        seen.add(href);
                        const snipEl = li.querySelector('.b_caption p, p');
                        const snippet = snipEl ? (snipEl.innerText || '').trim() : '';
                        items.push({ title, url: href, snippet });
                        if (items.length >= limit) break;
                    }
                    return items;
                }""",
                max_results,
            )

        if engine_key == "duckduckgo":
            return page.evaluate(
                """(limit) => {
                    const items = [];
                    const seen = new Set();
                    for (const art of document.querySelectorAll('article[data-testid="result"]')) {
                        const a = art.querySelector('a[data-testid="result-title-a"]');
                        if (!a) continue;
                        const href = a.href || '';
                        const title = (a.innerText || '').trim();
                        if (!href.startsWith('http') || !title || seen.has(href)) continue;
                        seen.add(href);
                        const snipEl = art.querySelector('[data-result="snippet"]');
                        const snippet = snipEl ? (snipEl.innerText || '').trim() : '';
                        items.push({ title, url: href, snippet });
                        if (items.length >= limit) break;
                    }
                    return items;
                }""",
                max_results,
            )

        return page.evaluate(
            """(limit) => {
                const items = [];
                const seen = new Set();
                for (const h3 of document.querySelectorAll('h3')) {
                    const a = h3.closest('a[href]');
                    if (!a) continue;
                    const href = a.href || '';
                    const title = (h3.innerText || '').trim();
                    if (!href.startsWith('http') || !title || seen.has(href)) continue;
                    seen.add(href);
                    items.push({ title, url: href, snippet: '' });
                    if (items.length >= limit) break;
                }
                return items;
            }""",
            max_results,
        )
