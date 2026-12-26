from typing import Dict
from urllib.parse import urlparse

from app.tools.browser.browser_manager import BrowserSessionManager


class PageReader:
    """DOM-based visible webpage reader (excludes passwords, hidden fields, and private inputs)."""

    def __init__(self, browser: BrowserSessionManager) -> None:
        self._browser = browser

    def read_page(self, max_chars: int = 3000, max_links: int = 15, max_headings: int = 15) -> Dict:
        page = self._browser.get_active_page(create_if_missing=False)
        if page is None:
            return {
                "success": False,
                "verified": False,
                "error": "No active browser page is open. Navigate to a website or run a search first.",
            }

        url = page.url
        title = (page.title() or "").strip()
        site_name = urlparse(url).netloc.removeprefix("www.") if url else ""

        headings = page.evaluate(
            """(limit) => {
                return Array.from(document.querySelectorAll('h1, h2, h3'))
                    .map(el => ({ level: el.tagName.toLowerCase(), text: (el.innerText || '').trim() }))
                    .filter(h => h.text.length > 0 && h.text.length < 220)
                    .slice(0, limit);
            }""",
            max_headings,
        )

        links = page.evaluate(
            """(limit) => {
                const seen = new Set();
                const out = [];
                for (const a of document.querySelectorAll('a[href]')) {
                    const href = a.href || '';
                    const text = (a.innerText || '').replace(/\\s+/g, ' ').trim();
                    if (!href.startsWith('http') || !text || text.length > 160 || seen.has(href)) continue;
                    seen.add(href);
                    out.push({ text, url: href });
                    if (out.length >= limit) break;
                }
                return out;
            }""",
            max_links,
        )

        tables = page.evaluate(
            """() => {
                return Array.from(document.querySelectorAll('table')).slice(0, 3).map(tbl => {
                    const rows = Array.from(tbl.querySelectorAll('tr')).slice(0, 8).map(tr =>
                        Array.from(tr.querySelectorAll('th, td')).slice(0, 6).map(cell => (cell.innerText || '').trim())
                    );
                    return rows;
                }).filter(rows => rows.length > 0);
            }"""
        )

        raw_text = page.evaluate(
            """() => {
                const body = document.body;
                if (!body) return '';
                return (body.innerText || '').trim();
            }"""
        )
        normalized = "\n".join(line.strip() for line in raw_text.splitlines() if line.strip())
        safe_max = max(200, min(max_chars, 8000))
        excerpt = normalized[:safe_max]

        return {
            "success": True,
            "verified": True,
            "url": url,
            "title": title,
            "site_name": site_name,
            "headings": headings,
            "links": links,
            "tables": tables,
            "text_length": len(normalized),
            "truncated": len(normalized) > len(excerpt),
            "text": excerpt,
            "placeholder": False,
            "note": f"Read '{title or url}' ({len(excerpt)} chars, {len(headings)} headings, {len(links)} links).",
        }
