import asyncio
import concurrent.futures
from typing import Dict, List

from pydantic import BaseModel, Field

from app.brain.llm_provider import LLMProvider
from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.browser.page_reader import PageReader
from app.tools.browser.search_engine import WebSearchService


class ResearchComparisonItem(BaseModel):
    title: str
    url: str
    key_points: List[str] = Field(default_factory=list)


class ResearchSummary(BaseModel):
    summary: str
    comparison: List[ResearchComparisonItem] = Field(default_factory=list)
    recommendation: str = ""


RESEARCH_SYSTEM_PROMPT = """You are NOVA AI's research assistant.
Compare and summarize ONLY the provided visited webpage extracts and search results.
Never invent URLs, facts, or claim to have visited pages not listed in the input.
Return ONLY valid JSON matching:
{
  "summary": "concise overall summary",
  "comparison": [
    { "title": "source title", "url": "exact source URL", "key_points": ["point 1", "point 2"] }
  ],
  "recommendation": "brief actionable takeaway"
}
"""


class ResearchAssistant:
    """Searches the web, reads top pages, and compares/summarizes using the existing LLMProvider."""

    def __init__(
        self,
        llm_provider: LLMProvider,
        browser_manager: BrowserSessionManager,
        search_service: WebSearchService,
        page_reader: PageReader,
    ) -> None:
        self._llm = llm_provider
        self._browser = browser_manager
        self._search = search_service
        self._reader = page_reader

    def research(self, topic: str, max_sources: int = 3, engine: str = "bing") -> Dict:
        safe_max = max(1, min(max_sources, 4))
        search_res = self._search.search(topic, engine=engine, max_results=safe_max + 2)
        if not search_res.get("success"):
            return search_res

        candidates = search_res.get("results", [])[:safe_max]
        if not candidates:
            return {
                "success": False,
                "verified": False,
                "topic": topic,
                "error": f"No visible search results found for '{topic}'.",
            }

        visited: List[Dict] = []
        for idx, item in enumerate(candidates):
            url = item["url"]
            try:
                if idx == 0:
                    self._browser.navigate(url, timeout_ms=12000)
                else:
                    self._browser.open_new_tab(url, timeout_ms=12000)
                page_data = self._reader.read_page(max_chars=1600, max_links=5, max_headings=8)
                visited.append(
                    {
                        "title": page_data.get("title") or item["title"],
                        "url": page_data.get("url") or url,
                        "snippet": item.get("snippet", ""),
                        "headings": [h["text"] for h in page_data.get("headings", [])[:6]],
                        "excerpt": page_data.get("text", "")[:1400],
                    }
                )
            except Exception as exc:
                visited.append(
                    {
                        "title": item["title"],
                        "url": url,
                        "snippet": item.get("snippet", ""),
                        "headings": [],
                        "excerpt": f"Could not load page content ({exc}). Rely on snippet only.",
                    }
                )

        user_prompt = (
            f"Research topic: {topic}\n\n"
            f"Visited sources ({len(visited)}):\n{visited}"
        )

        def _run_llm() -> ResearchSummary:
            return asyncio.run(
                self._llm.generate_structured(
                    system_prompt=RESEARCH_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    response_model=ResearchSummary,
                )
            )

        # Playwright's sync API holds an internal event loop on the worker thread,
        # so invoke asyncio.run() on a clean isolated thread.
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            summary_obj = pool.submit(_run_llm).result(timeout=45.0)

        sources = [{"title": v["title"], "url": v["url"]} for v in visited]
        return {
            "success": True,
            "verified": True,
            "topic": topic,
            "engine": engine,
            "sources": sources,
            "summary": summary_obj.summary,
            "comparison": [c.model_dump() for c in summary_obj.comparison],
            "recommendation": summary_obj.recommendation,
            "placeholder": False,
            "note": f"Researched {len(visited)} source(s): {summary_obj.summary}",
        }
