from unittest.mock import patch

from app.schemas.system import DatabaseStatus


def test_system_status_live_mongodb_connected(client):
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["engine"] == "mongodb"
    assert body["database"]["database"] == "nova_ai"
    assert body["database"]["status"] == "connected"
    assert isinstance(body["database"]["latency_ms"], (int, float))
    assert body["uptime_seconds"] >= 0


def test_system_status_reports_degraded_when_db_unavailable(client):
    disconnected = DatabaseStatus(
        status="disconnected",
        engine="mongodb",
        database="nova_ai",
        latency_ms=None,
        error="Unable to reach local MongoDB instance.",
    )
    with patch.object(client.app.state.mongo, "check_connection", return_value=disconnected):
        response = client.get("/api/v1/system/status")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "disconnected"
    assert body["database"]["error"] is not None
