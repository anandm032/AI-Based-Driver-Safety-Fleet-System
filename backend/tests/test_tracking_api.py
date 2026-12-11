"""Phase 8: GPS tracking ingestion, honest speed handling, overspeed rules."""


def _start_journey(client, auth_headers, driver_and_vehicle):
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
    client.post(
        f"/api/sensors/alcohol-screenings/{screening['id']}/result",
        json={"raw_reading": 12.0, "result": "pass", "warmup_ok": True,
              "calibrated": True, "sample_count": 5},
        headers=auth_headers,
    )
    started = client.post(f"/api/journeys/{journey['id']}/start", json={}, headers=auth_headers)
    assert started.status_code == 200
    return journey


def _point(journey_id, speed=None, limit=None, lat=17.44, lng=78.36):
    payload = {"journey_id": journey_id, "latitude": lat, "longitude": lng, "is_simulation": True}
    if speed is not None:
        payload["speed_kmh"] = speed
    if limit is not None:
        payload["speed_limit_kmh"] = limit
    return payload


def test_point_without_speed_stores_null_and_unknown(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(f"/api/sensors/journeys/{journey['id']}/track",
                    json=_point(journey["id"]), headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["speed_kmh"] is None  # absence of speed is never zero

    enriched = client.get(f"/api/sensors/journeys/{journey['id']}/track/enriched",
                          headers=auth_headers).json()
    assert enriched["points"][-1]["classification"] == "unknown"
    assert enriched["stats"]["points_with_speed"] == 0
    assert enriched["stats"]["max_speed_kmh"] is None


def test_speed_without_limit_is_never_classified_within_limit(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(f"/api/sensors/journeys/{journey['id']}/track",
                    json=_point(journey["id"], speed=120), headers=auth_headers)
    assert r.status_code == 201

    enriched = client.get(f"/api/sensors/journeys/{journey['id']}/track/enriched",
                          headers=auth_headers).json()
    assert enriched["points"][-1]["classification"] == "no_limit_available"

    # No overspeed violation may exist without an explicit limit.
    violations = client.get("/api/violations", headers=auth_headers).json()
    assert not any(v["violation_type"] == "overspeed" for v in violations)


def test_overspeed_with_explicit_limit_records_violation(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(f"/api/sensors/journeys/{journey['id']}/track",
                    json=_point(journey["id"], speed=95, limit=80), headers=auth_headers)
    assert r.status_code == 201

    violations = client.get(
        f"/api/violations?journey_id={journey['id']}", headers=auth_headers
    ).json()
    overspeed = [v for v in violations if v["violation_type"] == "overspeed"]
    assert len(overspeed) == 1
    assert overspeed[0]["source"] == "gps"
    assert overspeed[0]["verification_status"] == "pending"
    assert "80" in overspeed[0]["description"]  # the limit used is recorded

    events = client.get(f"/api/journeys/{journey['id']}/events", headers=auth_headers).json()
    assert any(e["event_type"] == "overspeed_detected" for e in events)


def test_within_limit_no_violation(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    client.post(f"/api/sensors/journeys/{journey['id']}/track",
                json=_point(journey["id"], speed=60, limit=80), headers=auth_headers)
    violations = client.get("/api/violations", headers=auth_headers).json()
    assert not any(v["violation_type"] == "overspeed" for v in violations)


def test_ingest_rejected_before_journey_starts(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    vehicle = driver_and_vehicle["vehicle"]
    journey = client.post(
        "/api/journeys",
        json={"driver_id": driver["id"], "vehicle_id": vehicle["id"]},
        headers=auth_headers,
    ).json()  # still 'scheduled'
    r = client.post(f"/api/sensors/journeys/{journey['id']}/track",
                    json=_point(journey["id"]), headers=auth_headers)
    assert r.status_code == 422
    assert "started" in r.json()["detail"].lower()


def test_implausible_speed_rejected(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(f"/api/sensors/journeys/{journey['id']}/track",
                    json=_point(journey["id"], speed=999), headers=auth_headers)
    assert r.status_code == 422
