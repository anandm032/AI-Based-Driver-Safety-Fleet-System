"""Vehicle + assignment rule tests."""


def _vehicle(client, auth_headers, reg: str, **overrides):
    payload = {"registration_number": reg, "make": "Mahindra", "model": "Bolero", "model_year": 2021, **overrides}
    return client.post("/api/vehicles", json=payload, headers=auth_headers)


def test_create_vehicle_and_duplicate_registration(client, auth_headers):
    assert _vehicle(client, auth_headers, "AP09BK1234").status_code == 201
    assert _vehicle(client, auth_headers, "ap09bk1234").status_code == 409  # normalized duplicate


def test_assignment_sets_vehicle_in_use(client, auth_headers, driver_and_vehicle):
    vehicle_id = driver_and_vehicle["vehicle"]["id"]
    fetched = client.get(f"/api/vehicles/{vehicle_id}", headers=auth_headers).json()
    assert fetched["status"] == "in_use"


def test_conflicting_active_assignment_blocked(client, auth_headers, driver_and_vehicle):
    driver2 = client.post(
        "/api/drivers",
        json={
            "full_name": "Second Driver",
            "license_number": "LIC-900",
            "license_expiry": "2030-01-01",
            "phone": "+919812345678",
        },
        headers=auth_headers,
    ).json()
    response = client.post(
        "/api/vehicles/assignments",
        json={
            "driver_id": driver2["id"],
            "vehicle_id": driver_and_vehicle["vehicle"]["id"],
            "assigned_from": "2026-02-01",
        },
        headers=auth_headers,
    )
    assert response.status_code == 409


def test_end_assignment_frees_vehicle(client, auth_headers, driver_and_vehicle):
    assignment = client.get(
        "/api/vehicles/assignments", params={"active_only": True}, headers=auth_headers
    ).json()[0]
    ended = client.post(
        f"/api/vehicles/assignments/{assignment['id']}/end",
        json={"assigned_to": "2026-03-01"},
        headers=auth_headers,
    )
    assert ended.status_code == 200
    vehicle = client.get(
        f"/api/vehicles/{driver_and_vehicle['vehicle']['id']}", headers=auth_headers
    ).json()
    assert vehicle["status"] == "available"


def test_assignment_history_includes_closed_and_names(client, auth_headers, driver_and_vehicle):
    assignment = client.get(
        "/api/vehicles/assignments", params={"active_only": True}, headers=auth_headers
    ).json()[0]
    client.post(
        f"/api/vehicles/assignments/{assignment['id']}/end",
        json={"assigned_to": "2026-03-01"},
        headers=auth_headers,
    )
    history = client.get("/api/vehicles/assignments/history", headers=auth_headers).json()
    assert len(history) == 1
    entry = history[0]
    assert entry["driver_code"] == driver_and_vehicle["driver"]["driver_code"]
    assert entry["driver_name"] == driver_and_vehicle["driver"]["full_name"]
    assert entry["vehicle_registration"] == "TEST01"
    assert entry["assigned_to"] is not None  # closed assignments appear in history
