from fastapi import APIRouter

from app.api.routes import agent, browser, files, health, memory, mobile, security, system, voice, workflows

root_router = APIRouter()
root_router.include_router(health.router)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system.router)
api_v1_router.include_router(agent.router)
api_v1_router.include_router(voice.router)
api_v1_router.include_router(browser.router)
api_v1_router.include_router(files.router)
api_v1_router.include_router(memory.router)
api_v1_router.include_router(security.router)
api_v1_router.include_router(workflows.router)
api_v1_router.include_router(mobile.router)
