"""Journey lifecycle, screening gate, violations and GPS tests."""


def _start_full_journey(client, auth_headers, driver_and_vehicle, screening_result="pass"):
    driver = driver_and_vehicle["driver"]
    vehicle = driver_and_vehicle["vehicle"]
    journey = client.post(
        "/api/journeys",
        json={"driver_id": driver["id"], "vehicle_id": vehicle["id"], "start_location": "Depot"},
        headers=auth_headers,
    ).json()
    client.post(f"/api/journeys/{journey['id']}/pre-checks", headers=auth_headers)
    screening = client.post(
        "/api/sensors/alcohol-screenings",
        json={"driver_id": driver["id"], "journey_id": journey["id"]},
        headers=auth_headers,
    ).json()
    result = client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/result",
        json={
            "raw_reading": 12.5,
            "result": screening_result,
            "warmup_ok": True,
            "calibrated": True,
            "sample_count": 5,
        },
        headers=auth_headers,
    )
    return journey, screening, result


def test_journey_requires_active_assignment(client, auth_headers):
    lone_driver = client.post(
        "/api/drivers",
        json={
            "full_name": "No Vehicle",
            "license_number": "LIC-777",
            "license_expiry": "2030-01-01",
            "phone": "+919876500000",
        },
        headers=auth_headers,
    ).json()
    vehicle = client.post(
        "/api/vehicles",
        json={"registration_number": "LONE01", "make": "Toyota", "model": "Hiace", "model_year": 2020},
        headers=auth_headers,
    ).json()
    response = client.post(
        "/api/journeys",
        json={"driver_id": lone_driver["id"], "vehicle_id": vehicle["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_start_blocked_without_passed_screening(client, auth_headers, driver_and_vehicle):
    journey, _, result = _start_full_journey(client, auth_headers, driver_and_vehicle, screening_result="inconclusive")
    assert result.status_code == 200
    response = client.post(f"/api/journeys/{journey['id']}/start", json={}, headers=auth_headers)
    assert response.status_code == 422
    assert "screening" in response.json()["detail"].lower()


def test_full_lifecycle_with_passing_screening(client, auth_headers, driver_and_vehicle):
    journey, _, _ = _start_full_journey(client, auth_headers, driver_and_vehicle)
    journey_id = journey["id"]

    started = client.post(
        f"/api/journeys/{journey_id}/start", json={"start_location": "Depot Gate"}, headers=auth_headers
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert started.json()["started_at"] is not None

    ended = client.post(
        f"/api/journeys/{journey_id}/end",
        json={"end_location": "Warehouse", "status": "completed"},
        headers=auth_headers,
    )
    assert ended.json()["status"] == "completed"
    assert ended.json()["ended_at"] is not None

    # Illegal transition: cannot end twice.
    assert client.post(
        f"/api/journeys/{journey_id}/end", json={"end_location": "X"}, headers=auth_headers
    ).status_code == 422

    events = client.get(f"/api/journeys/{journey_id}/events", headers=auth_headers).json()
    event_types = [e["event_type"] for e in events]
    assert event_types[0] == "created"
    assert "started" in event_types
    assert event_types[-1] == "ended_completed"


def test_violation_linked_to_journey_and_validation(client, auth_headers, driver_and_vehicle):
    journey, _, _ = _start_full_journey(client, auth_headers, driver_and_vehicle)
    client.post(f"/api/journeys/{journey['id']}/start", json={}, headers=auth_headers)

    ok = client.post(
        "/api/violations",
        json={
            "driver_id": driver_and_vehicle["driver"]["id"],
            "vehicle_id": driver_and_vehicle["vehicle"]["id"],
            "journey_id": journey["id"],
            "violation_type": "phone_usage",
            "severity": "major",
            "confidence": 0.87,
            "source": "camera",
        },
        headers=auth_headers,
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["verification_status"] == "pending"  # never auto-confirmed

    other_driver = client.post(
        "/api/drivers",
        json={
            "full_name": "Mismatch",
            "license_number": "LIC-555",
            "license_expiry": "2030-01-01",
            "phone": "+919876544444",
        },
        headers=auth_headers,
    ).json()
    mismatch = client.post(
        "/api/violations",
        json={
            "driver_id": other_driver["id"],
            "vehicle_id": driver_and_vehicle["vehicle"]["id"],
            "journey_id": journey["id"],
            "violation_type": "drowsiness",
        },
        headers=auth_headers,
    )
    assert mismatch.status_code == 422

    bad_type = client.post(
        "/api/violations",
        json={
            "driver_id": driver_and_vehicle["driver"]["id"],
            "vehicle_id": driver_and_vehicle["vehicle"]["id"],
            "violation_type": "texting_while_flying",
        },
        headers=auth_headers,
    )
    assert bad_type.status_code == 422


def test_verification_update(client, auth_headers, driver_and_vehicle):
    created = client.post(
        "/api/violations",
        json={
            "driver_id": driver_and_vehicle["driver"]["id"],
            "vehicle_id": driver_and_vehicle["vehicle"]["id"],
            "violation_type": "seatbelt",
            "confidence": 0.6,
        },
        headers=auth_headers,
    ).json()
    updated = client.patch(
        f"/api/violations/{created['id']}", json={"verification_status": "verified"}, headers=auth_headers
    )
    assert updated.json()["verification_status"] == "verified"


def test_gps_track_and_speed_stats(client, auth_headers, driver_and_vehicle):
    journey, _, _ = _start_full_journey(client, auth_headers, driver_and_vehicle)
    client.post(f"/api/journeys/{journey['id']}/start", json={}, headers=auth_headers)
    jid = journey["id"]

    points = [(17.44, 78.36, 40.0), (17.45, 78.37, 55.0), (17.46, 78.38, None)]
    for lat, lng, speed in points:
        payload = {"journey_id": jid, "latitude": lat, "longitude": lng, "is_simulation": True}
        if speed is not None:
            payload["speed_kmh"] = speed
        assert client.post("/api/sensors/gps-readings", json=payload, headers=auth_headers).status_code == 201

    track = client.get(f"/api/sensors/journeys/{jid}/track", headers=auth_headers).json()
    assert len(track) == 3
    assert track[2]["speed_kmh"] is None  # missing speed stored honestly, not zero

    stats = client.get(f"/api/sensors/journeys/{jid}/speed-stats", headers=auth_headers).json()
    assert stats["points"] == 3
    assert stats["points_with_speed"] == 2
    assert stats["max_speed_kmh"] == 55.0

    assert (
        client.post(
            "/api/sensors/gps-readings",
            json={"journey_id": jid, "latitude": 99.0, "longitude": 78.0},
            headers=auth_headers,
        ).status_code
        == 422
    )


def test_screening_pass_requires_valid_samples(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    screening = client.post(
        "/api/sensors/alcohol-screenings", json={"driver_id": driver["id"]}, headers=auth_headers
    ).json()
    # A 'pass' with no reading and no samples must be refused.
    response = client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/result",
        json={"result": "pass", "sample_count": 0},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_device_driven_evaluation(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    screening = client.post(
        "/api/sensors/alcohol-screenings",
        json={"driver_id": driver["id"], "is_simulation": True},
        headers=auth_headers,
    ).json()

    config = client.get("/api/sensors/screening-config", headers=auth_headers).json()
    assert config["min_samples"] >= 1
    assert "not BAC" in config["note"]

    evaluated = client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/evaluate", headers=auth_headers
    )
    assert evaluated.status_code == 200
    body = evaluated.json()
    assert body["result"] in {"pass", "failed", "inconclusive", "not_completed"}
    assert body["sample_count"] >= 1
    assert body["is_simulation"] is True
    assert body["notes"]  # evaluator reasons stored for explainability

    # A second evaluation must be refused: results are immutable once recorded.
    again = client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/evaluate", headers=auth_headers
    )
    assert again.status_code == 422

    events = client.get("/api/sensors/sensor-events?sensor_type=mq3", headers=auth_headers).json()
    assert any(e["event_type"] == "connected" for e in events)


def test_device_evaluation_requires_manager(client, auth_headers, driver_and_vehicle):
    # Drivers can read config but must not trigger device evaluations.
    config = client.get("/api/sensors/screening-config", headers=auth_headers)
    assert config.status_code == 200
    driver = driver_and_vehicle["driver"]
    screening = client.post(
        "/api/sensors/alcohol-screenings", json={"driver_id": driver["id"]}, headers=auth_headers
    ).json()
    headers = {"Authorization": "Bearer invalid-role-token"}
    denied = client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/evaluate", headers=headers
    )
    assert denied.status_code in {401, 403}


def test_journey_history_enrichment(client, auth_headers, driver_and_vehicle):
    journey, _, _ = _start_full_journey(client, auth_headers, driver_and_vehicle)
    history = client.get("/api/journeys/history", headers=auth_headers).json()
    entry = next(h for h in history if h["id"] == journey["id"])
    assert entry["driver_code"] == driver_and_vehicle["driver"]["driver_code"]
    assert entry["vehicle_registration"] == "TEST01"
    assert entry["latest_screening_result"] == "pass"
    assert entry["latest_screening_is_simulation"] is True  # honesty flag surfaced to UI
