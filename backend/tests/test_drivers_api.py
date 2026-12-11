"""Driver API tests."""


def test_create_driver_returns_code(client, auth_headers):
    response = client.post(
        "/api/drivers",
        json={
            "full_name": "Ravi Kumar",
            "license_number": "lic-100",
            "license_expiry": "2030-05-01",
            "phone": "+919876543210",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["driver_code"] == "DRV-0001"
    assert body["license_number"] == "LIC-100"  # normalized
    assert body["status"] == "active"


def test_duplicate_license_conflicts(client, auth_headers):
    first_payload = {
        "full_name": "Ravi Kumar",
        "license_number": "lic-100",
        "license_expiry": "2030-05-01",
        "phone": "+919876543210",
    }
    assert client.post("/api/drivers", json=first_payload, headers=auth_headers).status_code == 201

    duplicate_payload = {
        "full_name": "Another Driver",
        "license_number": "LIC-100",
        "license_expiry": "2030-05-01",
        "phone": "+919876543211",
    }
    assert client.post("/api/drivers", json=duplicate_payload, headers=auth_headers).status_code == 409


def test_invalid_status_rejected(client, auth_headers):
    payload = {
        "full_name": "Bad Status",
        "license_number": "LIC-200",
        "license_expiry": "2030-05-01",
        "phone": "+919876543212",
        "status": "sleeping",
    }
    assert client.post("/api/drivers", json=payload, headers=auth_headers).status_code == 422


def test_patch_and_soft_delete(client, auth_headers):
    created = client.post(
        "/api/drivers",
        json={
            "full_name": "Meera Singh",
            "license_number": "LIC-300",
            "license_expiry": "2031-01-01",
            "phone": "+919876543213",
        },
        headers=auth_headers,
    ).json()
    updated = client.patch(f"/api/drivers/{created['id']}", json={"status": "suspended"}, headers=auth_headers)
    assert updated.json()["status"] == "suspended"

    assert client.delete(f"/api/drivers/{created['id']}", headers=auth_headers).status_code == 204
    fetched = client.get(f"/api/drivers/{created['id']}", headers=auth_headers)
    assert fetched.json()["status"] == "inactive"


def test_missing_driver_404(client, auth_headers):
    assert client.get("/api/drivers/9999", headers=auth_headers).status_code == 404
