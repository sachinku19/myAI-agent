from unittest.mock import MagicMock

import pytest

from app.brain.research_assistant import ResearchAssistant, ResearchSummary
from app.tools.browser.browser_actions import BrowserActionsService
from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.browser.page_reader import PageReader
from app.tools.browser.search_engine import WebSearchService


def test_browser_url_validation_rejects_unsafe_schemes():
    for bad in ("", "file:///C:/Windows/win.ini", "javascript:alert(1)", "ftp://example.com"):
        with pytest.raises(ValueError):
            BrowserSessionManager.validate_url(bad)


def test_browser_status_endpoint_and_download_requires_confirmation(client):
    status = client.get("/api/v1/browser/status")
    assert status.status_code == 200
    assert status.json()["is_open"] is False

    tools = {t["name"]: t for t in client.get("/api/v1/agent/tools").json()}
    assert tools["browser_download"]["risk_level"] == "MEDIUM"
    assert tools["browser_download"]["requires_confirmation"] is True
    assert tools["browser_open"]["risk_level"] == "LOW"
    assert tools["browser_research"]["risk_level"] == "LOW"


def test_research_assistant_uses_existing_llm_provider_and_sources():
    class FakeLLM:
        async def generate_structured(self, system_prompt, user_prompt, response_model):
            return ResearchSummary(
                summary="React docs provide the official guide.",
                comparison=[
                    {
                        "title": "React Docs",
                        "url": "https://react.dev",
                        "key_points": ["Official docs", "Interactive tutorials"],
                    }
                ],
                recommendation="Start with react.dev.",
            )

    fake_browser = MagicMock()
    fake_search = MagicMock()
    fake_search.search.return_value = {
        "success": True,
        "results": [{"title": "React Docs", "url": "https://react.dev", "snippet": "Official"}],
    }
    fake_reader = MagicMock()
    fake_reader.read_page.return_value = {
        "title": "React",
        "url": "https://react.dev",
        "headings": [{"level": "h1", "text": "React"}],
        "text": "The library for web and native user interfaces.",
    }

    assistant = ResearchAssistant(FakeLLM(), fake_browser, fake_search, fake_reader)
    res = assistant.research("React.js learning", max_sources=1)
    assert res["success"] is True
    assert res["verified"] is True
    assert res["sources"][0]["url"] == "https://react.dev"
    assert "official" in res["summary"].lower()


def test_live_playwright_tabs_reader_scroll_screenshot():
    browser = BrowserSessionManager()
    reader = PageReader(browser)
    actions = BrowserActionsService(browser)
    search = WebSearchService(browser)
    try:
        opened = browser.open("https://example.com", headless=True, timeout_ms=15000)
        assert opened["success"] is True
        assert opened["tab_count"] == 1

        page_info = reader.read_page(max_chars=1200)
        assert page_info["success"] is True
        assert "Example Domain" in page_info["title"]
        assert len(page_info["text"]) > 20

        scrolled = actions.scroll("down", 300)
        assert scrolled["success"] is True

        shot = browser.capture_screenshot()
        assert shot["success"] is True
        assert shot["verified"] is True
        assert shot["preview_data_url"].startswith("data:image/png;base64,")

        # Multi-tab open, switch, close
        tab2 = browser.open_new_tab("https://www.iana.org/help/example-domains", timeout_ms=15000)
        assert tab2["tab_count"] == 2
        switched = browser.switch_tab(index=0)
        assert switched["success"] is True
        assert switched["active_tab_index"] == 0
        closed = browser.close_tab(index=1)
        assert closed["success"] is True
        assert closed["tab_count"] == 1

        # Bing search result extraction
        sr = search.search("official React documentation", engine="bing", max_results=3)
        assert sr["success"] is True
        assert sr["verified"] is True
    finally:
        browser.close()
