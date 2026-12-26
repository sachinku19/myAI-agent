from fastapi import APIRouter, Request

router = APIRouter(prefix="/browser", tags=["Browser"])


@router.get("/status", summary="Current Playwright browser session and active tab status")
def get_browser_status(request: Request) -> dict:
    return request.app.state.browser_manager.get_status()
