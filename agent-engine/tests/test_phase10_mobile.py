from datetime import datetime, timedelta, timezone

import pytest

from app.security.device_auth import RateLimiter


def test_mobile_rejects_unauthenticated_requests(client):
    assert client.get("/api/v1/mobile/status").status_code == 401
    assert client.get("/api/v1/mobile/tasks").status_code == 401
    assert client.get("/api/v1/mobile/approvals").status_code == 401
    assert client.post("/api/v1/mobile/chat", json={"message": "hello"}).status_code == 401


def test_mobile_pairing_status_ws_and_logout(client):
    # 1. Issue local 6-digit pairing code
    code_res = client.post("/api/v1/mobile/pairing/code")
    assert code_res.status_code == 200
    code = code_res.json()["pairing_code"]
    assert len(code) == 6

    # 2. Pair device
    pair_res = client.post(
        "/api/v1/mobile/pair",
        json={"pairing_code": code, "device_name": "Pixel Test", "platform": "android"},
    )
    assert pair_res.status_code == 200
    body = pair_res.json()
    device_id = body["device_id"]
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    try:
        # 3. Single-use pairing code cannot be reused
        reuse = client.post(
            "/api/v1/mobile/pair",
            json={"pairing_code": code, "device_name": "Rogue Phone"},
        )
        assert reuse.status_code == 401

        # 4. Authenticated status & sync work
        st = client.get("/api/v1/mobile/status", headers=headers)
        assert st.status_code == 200
        assert st.json()["online"] is True

        assert client.get("/api/v1/mobile/tasks", headers=headers).status_code == 200
        assert client.get("/api/v1/mobile/approvals", headers=headers).status_code == 200

        # 5. Authenticated WebSocket connects & answers ping
        with client.websocket_connect(f"/api/v1/mobile/ws?token={token}") as ws:
            welcome = ws.receive_json()
            assert welcome["event"] == "connected"
            ws.send_json({"event": "ping"})
            pong = ws.receive_json()
            assert pong["event"] == "pong"

        # 6. Expired token rejected
        expired_iso = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        client.app.state.device_auth._collection().update_one(
            {"device_id": device_id},
            {"$set": {"expires_at": expired_iso}},
        )
        assert client.get("/api/v1/mobile/status", headers=headers).status_code == 401

        # Restore expiry then test logout revocation
        future_iso = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        client.app.state.device_auth._collection().update_one(
            {"device_id": device_id},
            {"$set": {"expires_at": future_iso}},
        )
        assert client.post("/api/v1/mobile/logout", headers=headers).status_code == 200
        assert client.get("/api/v1/mobile/status", headers=headers).status_code == 401
    finally:
        client.app.state.device_auth._collection().delete_one({"device_id": device_id})


def test_mobile_websocket_rejects_unauthorized_token(client):
    with pytest.raises(Exception):
        with client.websocket_connect("/api/v1/mobile/ws?token=invalid_token"):
            pass


def test_rate_limiter_enforces_limit():
    rl = RateLimiter(max_requests=3, window_seconds=60)
    assert rl.allow("dev1") is True
    assert rl.allow("dev1") is True
    assert rl.allow("dev1") is True
    assert rl.allow("dev1") is False
