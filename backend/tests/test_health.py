"""Health-check contract tests. Expand as routes are added in later phases."""


def test_health_returns_ok(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"]
    assert body["app_version"]
    assert body["environment"] in {"development", "production", "staging", "testing"}
    assert isinstance(body["timestamp"], float)


def test_unknown_api_route_returns_404(client):
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
