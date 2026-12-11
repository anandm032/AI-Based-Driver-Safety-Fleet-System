"""Authentication and role-based access tests."""


def test_login_success_and_me(client, auth_headers):
    me = client.get("/api/auth/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
    assert me.json()["role"] == "admin"


def test_login_wrong_password(client):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_login_unknown_user(client):
    response = client.post("/api/auth/login", json={"username": "ghost", "password": "whatever"})
    assert response.status_code == 401


def test_protected_route_rejects_anonymous(client):
    assert client.get("/api/drivers").status_code == 403  # HTTPBearer missing credentials


def test_protected_route_rejects_bad_token(client):
    response = client.get("/api/drivers", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401


def test_health_is_public(client):
    assert client.get("/api/health").status_code == 200


def test_admin_only_user_management(client, auth_headers):
    # Non-admin users cannot create accounts.
    user = client.post(
        "/api/users",
        json={
            "username": "manager1",
            "email": "manager1@fleet.local",
            "password": "manager-pass-123",
            "role": "fleet_manager",
        },
        headers=auth_headers,
    )
    assert user.status_code == 201

    manager_login = client.post(
        "/api/auth/login", json={"username": "manager1", "password": "manager-pass-123"}
    )
    manager_token = manager_login.json()["access_token"]
    manager_headers = {"Authorization": f"Bearer {manager_token}"}

    # fleet_manager cannot manage users (below admin).
    denied = client.post(
        "/api/users",
        json={
            "username": "sneak",
            "email": "sneak@fleet.local",
            "password": "sneaky-pass-123",
            "role": "admin",
        },
        headers=manager_headers,
    )
    assert denied.status_code == 403

    # But a manager CAN register drivers (manager-level operation).
    ok = client.post(
        "/api/drivers",
        json={
            "full_name": "Manager Made",
            "license_number": "LIC-MGR-1",
            "license_expiry": "2030-01-01",
            "phone": "+919876500001",
        },
        headers=manager_headers,
    )
    assert ok.status_code == 201


def test_driver_account_linked_to_profile(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    account = client.post(
        "/api/users",
        json={
            "username": "driver1",
            "email": "driver1@fleet.local",
            "password": "driver-pass-123",
            "role": "driver",
            "driver_id": driver["id"],
        },
        headers=auth_headers,
    )
    assert account.status_code == 201

    login = client.post("/api/auth/login", json={"username": "driver1", "password": "driver-pass-123"})
    driver_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Driver can read own profile.
    me = client.get("/api/drivers/me", headers=driver_headers)
    assert me.status_code == 200
    assert me.json()["driver_code"] == driver["driver_code"]

    # Driver cannot register new drivers.
    denied = client.post(
        "/api/drivers",
        json={
            "full_name": "Should Fail",
            "license_number": "LIC-X",
            "license_expiry": "2030-01-01",
            "phone": "+919876500002",
        },
        headers=driver_headers,
    )
    assert denied.status_code == 403

    # Driver cannot list all users.
    assert client.get("/api/users", headers=driver_headers).status_code == 403


def test_driver_account_requires_linked_driver(client, auth_headers):
    response = client.post(
        "/api/users",
        json={
            "username": "orphan",
            "email": "orphan@fleet.local",
            "password": "orphan-pass-123",
            "role": "driver",
        },
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_weak_password_rejected(client, auth_headers):
    response = client.post(
        "/api/users",
        json={
            "username": "weakpw",
            "email": "weak@fleet.local",
            "password": "short",
            "role": "fleet_manager",
        },
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_duplicate_driver_account_conflict(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    payload = {
        "username": "first-acct",
        "email": "first@fleet.local",
        "password": "first-pass-123",
        "role": "driver",
        "driver_id": driver["id"],
    }
    assert client.post("/api/users", json=payload, headers=auth_headers).status_code == 201

    duplicate = dict(payload, username="second-acct", email="second@fleet.local")
    assert client.post("/api/users", json=duplicate, headers=auth_headers).status_code == 409


def test_password_change_flow(client, auth_headers):
    changed = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin-password", "new_password": "new-admin-pass-123"},
        headers=auth_headers,
    )
    assert changed.status_code == 204

    relogin = client.post("/api/auth/login", json={"username": "admin", "password": "new-admin-pass-123"})
    assert relogin.status_code == 200

    wrong_current = client.post(
        "/api/auth/change-password",
        json={"current_password": "nope", "new_password": "another-pass-123"},
        headers={"Authorization": f"Bearer {relogin.json()['access_token']}"},
    )
    assert wrong_current.status_code == 422
