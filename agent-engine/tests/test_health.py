def test_health_endpoint_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "NOVA AI Agent Engine"
    assert body["version"] == "0.1.0"
    assert "timestamp" in body
