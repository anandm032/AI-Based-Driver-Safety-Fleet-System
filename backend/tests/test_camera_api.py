"""Phase 9: camera detection ingestion, confidence gating, temporal honesty."""

from test_tracking_api import _start_journey  # same tests/ directory


def _run(journey_id, detections, device_id="simulated-camera"):
    return {
        "journey_id": journey_id,
        "detections": [
            {"violation_type": t, "confidence": c, "frame_id": f} for t, c, f in detections
        ],
        "device_id": device_id,
        "is_simulation": True,
    }


def test_config_endpoint(client, auth_headers):
    r = client.get("/api/camera/config", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert 0.0 < body["confidence_threshold"] <= 1.0
    assert "never confirmed" in body["note"]


def test_confident_detection_creates_pending_violation(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(
        "/api/camera/runs",
        json=_run(journey["id"], [("phone_usage", 0.91, "f1")]),
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["violations_created"] == 1
    assert body["outcomes"][0]["verification_status"] == "pending"
    assert body["outcomes"][0]["violation_id"] is not None

    violations = client.get(
        f"/api/violations?journey_id={journey['id']}", headers=auth_headers
    ).json()
    assert violations[0]["source"] == "camera"
    assert violations[0]["verification_status"] == "pending"  # never auto-confirmed


def test_low_confidence_is_uncertain_and_raises_nothing(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(
        "/api/camera/runs",
        json=_run(journey["id"], [("drowsiness", 0.42, "f2")]),
        headers=auth_headers,
    )
    body = r.json()
    assert body["violations_created"] == 0
    assert body["uncertain_count"] == 1
    assert body["outcomes"][0]["verification_status"] == "uncertain"
    assert body["outcomes"][0]["violation_id"] is None

    violations = client.get(
        f"/api/violations?journey_id={journey['id']}", headers=auth_headers
    ).json()
    assert not any(v["violation_type"] == "drowsiness" for v in violations)


def test_mixed_run_and_journey_event(client, auth_headers, driver_and_vehicle):
    journey = _start_journey(client, auth_headers, driver_and_vehicle)
    r = client.post(
        "/api/camera/runs",
        json=_run(
            journey["id"],
            [("smoking", 0.88, "f3"), ("seatbelt", 0.51, "f4")],
        ),
        headers=auth_headers,
    )
    body = r.json()
    assert body["violations_created"] == 1
    assert body["uncertain_count"] == 1

    events = client.get(f"/api/journeys/{journey['id']}/events", headers=auth_headers).json()
    assert any(e["event_type"] == "camera_run" for e in events)


def test_rejected_before_journey_starts_and_invalid_type(client, auth_headers, driver_and_vehicle):
    driver = driver_and_vehicle["driver"]
    vehicle = driver_and_vehicle["vehicle"]
    journey = client.post(
        "/api/journeys",
        json={"driver_id": driver["id"], "vehicle_id": vehicle["id"]},
        headers=auth_headers,
    ).json()  # still scheduled
    r = client.post(
        "/api/camera/runs", json=_run(journey["id"], [("phone_usage", 0.9, "f5")]), headers=auth_headers
    )
    assert r.status_code == 422

    # Overspeed is GPS-domain, never a camera type.
    bad = client.post(
        "/api/camera/runs",
        json=_run(journey["id"], [("overspeed", 0.9, "f6")]),
        headers=auth_headers,
    )
    assert bad.status_code in {422, 404}
