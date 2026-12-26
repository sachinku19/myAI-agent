from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

router = APIRouter(prefix="/mobile", tags=["Mobile Companion"])


class PairDeviceRequest(BaseModel):
    pairing_code: str = Field(..., min_length=6, max_length=6)
    device_name: str = Field(..., min_length=1, max_length=80)
    platform: str = Field(default="android", max_length=32)


class MobileChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    idempotency_key: Optional[str] = Field(default=None, min_length=4, max_length=128)
    input_mode: str = Field(default="text", pattern="^(text|voice)$")


def _extract_bearer(authorization: Optional[str]) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer token.")
    return authorization.split(" ", 1)[1].strip()


def _require_device(request: Request, authorization: Optional[str]) -> dict:
    token = _extract_bearer(authorization)
    auth = request.app.state.device_auth
    if not auth.rate_limiter.allow(token[:16]):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please slow down.")
    device = auth.verify_token(token)
    if device is None:
        raise HTTPException(status_code=401, detail="Device token expired, revoked, or unauthorized.")
    return device


@router.post("/pairing/code", summary="Generate a local 6-digit single-use pairing code (loopback only)")
def generate_pairing_code(request: Request) -> dict:
    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(status_code=403, detail="Pairing codes can only be generated locally on the desktop host.")
    return request.app.state.device_auth.issue_pairing_code()


@router.post("/pair", summary="Pair an Android companion device with a 6-digit pairing code")
def pair_device(payload: PairDeviceRequest, request: Request) -> dict:
    res = request.app.state.device_auth.pair_device(
        pairing_code=payload.pairing_code,
        device_name=payload.device_name,
        platform=payload.platform,
    )
    if res is None:
        raise HTTPException(status_code=401, detail="Invalid or expired pairing code.")
    request.app.state.audit_logger.log_event(
        event_type="device_paired",
        decision="ALLOW",
        risk_level="LOW",
        summary=f"Paired device '{res['device_name']}' ({res['device_id']}).",
        input_mode="mobile",
    )
    return res


@router.post("/logout", summary="Revoke the active device session token")
def logout_device(request: Request, authorization: Optional[str] = Header(default=None)) -> dict:
    token = _extract_bearer(authorization)
    revoked = request.app.state.device_auth.revoke_token(token)
    if not revoked:
        raise HTTPException(status_code=401, detail="Token not found or already revoked.")
    return {"logged_out": True}


@router.get("/status", summary="Authenticated Windows agent online & system status")
def mobile_status(request: Request, authorization: Optional[str] = Header(default=None)) -> dict:
    device = _require_device(request, authorization)
    db_status = request.app.state.mongo.check_connection().model_dump()
    return {
        "online": True,
        "device_id": device["device_id"],
        "device_name": device["device_name"],
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/tasks", summary="Synchronize task history to companion app")
def mobile_tasks(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    authorization: Optional[str] = Header(default=None),
) -> list:
    _require_device(request, authorization)
    return request.app.state.task_manager.list_tasks(limit=limit)


@router.get("/approvals", summary="List pending user confirmations")
def mobile_approvals(request: Request, authorization: Optional[str] = Header(default=None)) -> list:
    _require_device(request, authorization)
    tasks = request.app.state.task_manager.list_tasks(limit=50)
    return [t for t in tasks if t.get("status") == "pending_confirmation"]


@router.post("/chat", summary="Send a command from Android to the Windows NOVA AI agent")
async def mobile_chat(
    payload: MobileChatRequest,
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> dict:
    _require_device(request, authorization)
    return await request.app.state.task_manager.handle_chat(
        user_message=payload.message.strip(),
        idempotency_key=payload.idempotency_key,
        input_mode=payload.input_mode,
    )


@router.post("/tasks/{task_id}/approve", summary="Approve a pending task from Android")
def mobile_approve(
    task_id: str,
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> dict:
    _require_device(request, authorization)
    return request.app.state.task_manager.approve_task(task_id)


@router.post("/tasks/{task_id}/reject", summary="Reject a pending task from Android")
def mobile_reject(
    task_id: str,
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> dict:
    _require_device(request, authorization)
    return request.app.state.task_manager.reject_task(task_id)


@router.websocket("/ws")
async def mobile_websocket(websocket: WebSocket, token: str = Query(default="")) -> None:
    auth = websocket.app.state.device_auth
    device = auth.verify_token(token)
    if device is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    await websocket.send_json(
        {
            "event": "connected",
            "device_id": device["device_id"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    try:
        while True:
            msg = await websocket.receive_json()
            if msg.get("event") == "ping":
                pending = [
                    t["task_id"]
                    for t in websocket.app.state.task_manager.list_tasks(limit=25)
                    if t.get("status") == "pending_confirmation"
                ]
                await websocket.send_json(
                    {
                        "event": "pong",
                        "pending_approvals": len(pending),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
    except WebSocketDisconnect:
        return
