"""In-Vehicle Driver Terminal & Public Cross-Company Verification routes."""

from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_db
from app.schemas.assignment import AssignmentCreate
from app.schemas.journey import JourneyCreate, JourneyEnd, JourneyStart
from app.schemas.sensor import GpsReadingCreate
from app.schemas.violation import ViolationCreate
from app.services import (
    alert_service,
    driver_service,
    gps_service,
    journey_service,
    vehicle_service,
    violation_service,
)
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_

router = APIRouter(prefix="/terminal", tags=["terminal"])


class DriverScanBindRequest(BaseModel):
    driver_identifier: str = Field(min_length=2, max_length=60)
    vehicle_registration: str = Field(min_length=2, max_length=30)
    start_location: str = Field(default="In-Vehicle Terminal", max_length=255)


class TerminalAlcoholRequest(BaseModel):
    driver_id: int
    journey_id: int
    result: str = Field(pattern="^(pass|failed|inconclusive|not_completed)$")
    raw_reading: float | None = 0.02
    notes: str = ""


class TerminalStartRequest(BaseModel):
    journey_id: int
    start_location: str = Field(default="In-Vehicle Terminal", max_length=255)


class TerminalViolationRequest(BaseModel):
    driver_id: int
    vehicle_id: int
    journey_id: int
    violation_type: str
    severity: str = "major"
    confidence: float = 0.92
    source: str = "camera"
    description: str = ""


class TerminalFinishRequest(BaseModel):
    journey_id: int
    opening_driver_code: str
    closing_driver_identifier: str
    end_location: str = Field(default="Destination", max_length=255)
    simulated_distance_km: float | None = None


def _resolve_driver(db: Session, identifier: str) -> models.Driver:
    cleaned = identifier.strip().upper()
    driver = db.scalar(select(models.Driver).where(models.Driver.driver_code == cleaned))
    if driver is None:
        driver = driver_service.get_by_license(db, cleaned)
    if driver is None:
        raise NotFoundError("Driver", identifier)
    return driver


@router.get("/vehicles")
def list_terminal_vehicles(db: Session = Depends(get_db)):
    vehicles = vehicle_service.list_vehicles(db)
    return [
        {
            "id": v.id,
            "vehicle_code": v.vehicle_code,
            "registration_number": v.registration_number,
            "make": v.make,
            "model": v.model,
            "status": v.status,
        }
        for v in vehicles
    ]


@router.post("/bind-and-init")
def bind_driver_and_init_journey(payload: DriverScanBindRequest, db: Session = Depends(get_db)):
    try:
        driver = _resolve_driver(db, payload.driver_identifier)
        vehicle = vehicle_service.get_by_registration(db, payload.vehicle_registration)
        if vehicle is None:
            vehicle = db.scalar(
                select(models.Vehicle).where(
                    models.Vehicle.vehicle_code == payload.vehicle_registration.strip().upper()
                )
            )
        if vehicle is None:
            raise NotFoundError("Vehicle", payload.vehicle_registration)

        open_assignments = vehicle_service.list_assignments(db, vehicle_id=vehicle.id, active_only=True)
        if open_assignments:
            existing = open_assignments[0]
            if existing.driver_id != driver.id:
                raise ConflictError(
                    f"Vehicle {vehicle.registration_number} is currently bound to another driver."
                )
            assignment = existing
        else:
            assignment = vehicle_service.assign_driver(
                db,
                AssignmentCreate(
                    driver_id=driver.id,
                    vehicle_id=vehicle.id,
                    assigned_from=date.today(),
                    notes="Bound via In-Vehicle Driver Terminal ID scan",
                ),
            )

        journey = journey_service.create_journey(
            db,
            JourneyCreate(
                driver_id=driver.id,
                vehicle_id=vehicle.id,
                start_location=payload.start_location,
            ),
        )
        journey = journey_service.start_pre_checks(db, journey.id)
        profile = driver_service.get_driver_profile(db, driver_id=driver.id)

        return {
            "driver": {
                "id": driver.id,
                "driver_code": driver.driver_code,
                "full_name": driver.full_name,
                "license_number": driver.license_number,
                "total_km": driver.total_km,
                "current_score": profile["current_score"],
            },
            "vehicle": {
                "id": vehicle.id,
                "vehicle_code": vehicle.vehicle_code,
                "registration_number": vehicle.registration_number,
                "make": vehicle.make,
                "model": vehicle.model,
            },
            "assignment_id": assignment.id,
            "journey_id": journey.id,
            "journey_status": journey.status,
        }
    except (NotFoundError, ConflictError, ValidationError_, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 409 if isinstance(exc, ConflictError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/alcohol-screening")
def record_terminal_alcohol_screening(payload: TerminalAlcoholRequest, db: Session = Depends(get_db)):
    screening = models.AlcoholScreening(
        driver_id=payload.driver_id,
        journey_id=payload.journey_id,
        device_id="in-vehicle-mq3-terminal",
        is_simulation=True,
        raw_reading=payload.raw_reading,
        result=payload.result,
        warmup_ok=True,
        calibrated=True,
        sample_count=3,
        notes=payload.notes,
    )
    db.add(screening)
    db.commit()
    db.refresh(screening)
    return {"id": screening.id, "result": screening.result, "raw_reading": screening.raw_reading}


@router.post("/start-journey")
def terminal_start_journey(payload: TerminalStartRequest, db: Session = Depends(get_db)):
    try:
        journey = journey_service.start_journey(
            db, payload.journey_id, JourneyStart(start_location=payload.start_location)
        )
        alerts = alert_service.list_owner_alerts(db, journey_id=journey.id)
        return {
            "journey_id": journey.id,
            "status": journey.status,
            "started_at": journey.started_at,
            "owner_alerts_count": len(alerts),
            "latest_alert": alerts[0].message if alerts else None,
        }
    except (NotFoundError, InvalidTransitionError) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/violation")
def terminal_record_violation(payload: TerminalViolationRequest, db: Session = Depends(get_db)):
    try:
        v = violation_service.record_violation(
            db,
            ViolationCreate(
                driver_id=payload.driver_id,
                vehicle_id=payload.vehicle_id,
                journey_id=payload.journey_id,
                violation_type=payload.violation_type,
                severity=payload.severity,
                confidence=payload.confidence,
                source=payload.source,
                description=payload.description,
            ),
        )
        profile = driver_service.get_driver_profile(db, driver_id=payload.driver_id)
        return {
            "violation_id": v.id,
            "violation_type": v.violation_type,
            "severity": v.severity,
            "updated_score": profile["current_score"],
        }
    except (NotFoundError, ValidationError_) as exc:
        code = 404 if isinstance(exc, NotFoundError) else 422
        raise HTTPException(status_code=code, detail=str(exc))


@router.post("/periodic-alcohol-missed")
def terminal_periodic_alcohol_missed(journey_id: int, db: Session = Depends(get_db)):
    journey = journey_service.get_by_id(db, journey_id)
    driver = journey.driver
    vehicle = journey.vehicle
    msg = (
        f"Periodic alcohol check skipped/missed on active journey #{journey.id} "
        f"by driver {driver.driver_code if driver else journey.driver_id} "
        f"(vehicle {vehicle.registration_number if vehicle else journey.vehicle_id})."
    )
    alert = alert_service.create_owner_alert(
        db,
        driver_id=journey.driver_id,
        vehicle_id=journey.vehicle_id,
        journey_id=journey.id,
        alert_type="periodic_alcohol_missed",
        severity="high",
        message=msg,
    )
    db.commit()
    return {"alert_id": alert.id, "message": alert.message}


@router.post("/finish-and-logout")
def terminal_finish_and_logout(payload: TerminalFinishRequest, db: Session = Depends(get_db)):
    try:
        closing_driver = _resolve_driver(db, payload.closing_driver_identifier)
        if closing_driver.driver_code != payload.opening_driver_code.strip().upper():
            raise HTTPException(
                status_code=422,
                detail=(
                    f"ID mismatch: opening ID was {payload.opening_driver_code}, "
                    f"but closing ID scanned is {closing_driver.driver_code}."
                ),
            )

        journey = journey_service.get_by_id(db, payload.journey_id)
        if payload.simulated_distance_km and payload.simulated_distance_km > 0:
            deg_lat = payload.simulated_distance_km / 111.32
            gps_service.record_gps_point(
                db,
                GpsReadingCreate(
                    journey_id=journey.id,
                    latitude=9.9312,
                    longitude=76.2673,
                    speed_kmh=55.0,
                    satellites=9,
                    is_simulation=True,
                ),
            )
            gps_service.record_gps_point(
                db,
                GpsReadingCreate(
                    journey_id=journey.id,
                    latitude=9.9312 + deg_lat,
                    longitude=76.2673,
                    speed_kmh=58.0,
                    satellites=9,
                    is_simulation=True,
                ),
            )

        ended = journey_service.end_journey(
            db,
            journey.id,
            JourneyEnd(end_location=payload.end_location, status="completed"),
        )
        profile = driver_service.get_driver_profile(db, driver_id=closing_driver.id)
        return {
            "verified": True,
            "driver_code": closing_driver.driver_code,
            "full_name": closing_driver.full_name,
            "trip_distance_km": ended.distance_km,
            "total_km": profile["total_km"],
            "final_score": profile["current_score"],
            "logged_out_at": datetime.utcnow().isoformat(),
        }
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/verify-driver")
def public_verify_driver(query: str, db: Session = Depends(get_db)):
    try:
        driver = _resolve_driver(db, query)
        return driver_service.get_driver_profile(db, driver_id=driver.id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))






import base64
import cv2
import numpy as np

_YOLO_MODEL = None
_YOLO_INIT_ATTEMPTED = False
_YOLO_ERR = ""


def _get_yolo_model():
    global _YOLO_MODEL, _YOLO_INIT_ATTEMPTED, _YOLO_ERR
    if _YOLO_INIT_ATTEMPTED:
        return _YOLO_MODEL
    _YOLO_INIT_ATTEMPTED = True
    try:
        from ultralytics import YOLO
        _YOLO_MODEL = YOLO("yolov8n.pt")
    except Exception as exc:
        _YOLO_ERR = f"{type(exc).__name__}: {exc}"
        _YOLO_MODEL = None
    return _YOLO_MODEL


def _diagonal_strap_score(chest_gray: np.ndarray, left_to_right: bool) -> float:
    """Measure edge energy along a diagonal band across the chest box."""
    h, w = chest_gray.shape[:2]
    if h < 12 or w < 12:
        return 0.0
    gx = np.abs(cv2.Sobel(chest_gray, cv2.CV_64F, 1, 0, ksize=3))
    gy = np.abs(cv2.Sobel(chest_gray, cv2.CV_64F, 0, 1, ksize=3))
    edge_mag = gx + gy

    # Sample ~60 points along the diagonal and average a 5px neighborhood around each point
    steps = 60
    ys = np.linspace(int(h * 0.1), int(h * 0.9), steps).astype(int)
    if left_to_right:
        xs = np.linspace(int(w * 0.15), int(w * 0.85), steps).astype(int)
    else:
        xs = np.linspace(int(w * 0.85), int(w * 0.15), steps).astype(int)

    samples: list[float] = []
    for x, y in zip(xs, ys):
        y0, y1 = max(0, y - 2), min(h, y + 3)
        x0, x1 = max(0, x - 2), min(w, x + 3)
        patch = edge_mag[y0:y1, x0:x1]
        if patch.size > 0:
            samples.append(float(np.mean(patch)))
    return float(np.mean(samples)) if samples else 0.0


def _estimate_person_cues(frame: np.ndarray, person_box: tuple[int, int, int, int] | None):
    """Prototype cues on a person box: eye detail, chest edge density, and diagonal strap score."""
    if person_box is None:
        return None, None, None
    x1, y1, x2, y2 = person_box
    h_img, w_img = frame.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w_img, x2), min(h_img, y2)
    pw, ph = x2 - x1, y2 - y1
    if pw < 60 or ph < 80:
        return None, None, None

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    ey1, ey2 = y1 + int(ph * 0.14), y1 + int(ph * 0.28)
    ex1, ex2 = x1 + int(pw * 0.22), x1 + int(pw * 0.78)
    eye_crop = gray[ey1:ey2, ex1:ex2]
    eye_lap_var = float(cv2.Laplacian(eye_crop, cv2.CV_64F).var()) if eye_crop.size > 0 else 999.0

    cy1, cy2 = y1 + int(ph * 0.35), y1 + int(ph * 0.72)
    cx1, cx2 = x1 + int(pw * 0.18), x1 + int(pw * 0.82)
    chest_crop = gray[cy1:cy2, cx1:cx2]
    sobelx = np.abs(cv2.Sobel(chest_crop, cv2.CV_64F, 1, 0, ksize=3))
    sobely = np.abs(cv2.Sobel(chest_crop, cv2.CV_64F, 0, 1, ksize=3))
    diag_energy = float(np.mean((sobelx + sobely) > 65)) if chest_crop.size > 0 else 1.0

    strap_score = max(
        _diagonal_strap_score(chest_crop, left_to_right=True),
        _diagonal_strap_score(chest_crop, left_to_right=False),
    )

    return eye_lap_var, diag_energy, strap_score


class WebcamFrameRequest(BaseModel):
    driver_id: int
    vehicle_id: int
    journey_id: int
    image_base64: str
    focus_mode: str = Field(default="auto", max_length=32)


@router.post("/analyze-frame")
def terminal_analyze_webcam_frame(payload: WebcamFrameRequest, db: Session = Depends(get_db)):
    try:
        raw_b64 = payload.image_base64.split(",")[-1]
        img_bytes = base64.b64decode(raw_b64)
        np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid camera frame image")

        detected_objects: list[str] = []
        phone_confidence = 0.0
        best_person_box: tuple[int, int, int, int] | None = None
        best_person_area = 0

        model = _get_yolo_model()
        if model is not None:
            results = model.predict(frame, imgsz=320, conf=0.35, verbose=False)
            for r in results:
                names = r.names or {}
                for box in r.boxes:
                    cls_id = int(box.cls[0].item())
                    label = str(names.get(cls_id, cls_id))
                    conf_val = float(box.conf[0].item())
                    detected_objects.append(f"{label}({conf_val:.2f})")
                    if label == "cell phone" and conf_val > phone_confidence:
                        phone_confidence = round(conf_val, 2)
                    elif label == "person":
                        x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                        area = max(0, x2 - x1) * max(0, y2 - y1)
                        if area > best_person_area:
                            best_person_area = area
                            best_person_box = (x1, y1, x2, y2)

        eye_sharpness, chest_edge_ratio, strap_score = _estimate_person_cues(frame, best_person_box)

        detected_violation: str | None = None
        confidence = 0.0
        yolo_note = f" [YOLO err: {_YOLO_ERR}]" if (_YOLO_ERR and model is None) else ""
        cue_info = ""
        if eye_sharpness is not None and chest_edge_ratio is not None and strap_score is not None:
            cue_info = f" (eye_var={eye_sharpness:.1f}, chest_edge={chest_edge_ratio:.3f}, strap={strap_score:.1f})"
        reason = f"No violation triggered{cue_info}{yolo_note}"

        if payload.focus_mode == "auto":
            if phone_confidence >= 0.45:
                detected_violation = "phone_usage"
                confidence = max(0.76, phone_confidence)
                reason = f"YOLO detected cell phone in live frame (conf {phone_confidence:.2f})"
            elif eye_sharpness is not None and eye_sharpness < 35.0:
                detected_violation = "drowsiness"
                confidence = 0.78
                reason = f"Low eye-region detail/closure heuristic on person box (eye_var={eye_sharpness:.1f})"
            elif strap_score is not None and strap_score < 22.0:
                detected_violation = "seatbelt"
                confidence = 0.77
                reason = f"Low diagonal strap edge score across chest region (strap={strap_score:.1f})"
        elif payload.focus_mode in ("phone_usage", "seatbelt", "smoking", "drowsiness"):
            detected_violation = payload.focus_mode
            confidence = 0.86
            reason = f"Live webcam frame captured under '{payload.focus_mode}' inspection mode"

        profile = driver_service.get_driver_profile(db, driver_id=payload.driver_id)
        updated_score = profile["current_score"]
        violation_created = False

        if detected_violation and confidence >= 0.75:
            v = violation_service.record_violation(
                db,
                ViolationCreate(
                    driver_id=payload.driver_id,
                    vehicle_id=payload.vehicle_id,
                    journey_id=payload.journey_id,
                    violation_type=detected_violation,
                    severity="critical" if detected_violation == "drowsiness" else "major",
                    confidence=confidence,
                    source="camera",
                    description=f"Webcam AI analysis: {reason}",
                ),
            )
            violation_created = True
            updated_score = driver_service.get_driver_profile(db, driver_id=payload.driver_id)["current_score"]
            alert_service.create_owner_alert(
                db,
                driver_id=payload.driver_id,
                vehicle_id=payload.vehicle_id,
                journey_id=payload.journey_id,
                alert_type=f"camera_{detected_violation}",
                severity="high",
                message=f"Webcam violation #{v.id} ({detected_violation}) on journey #{payload.journey_id} ? Score: {updated_score}/100",
            )
            db.commit()

        return {
            "faces_detected": 1 if best_person_box is not None else 0,
            "eyes_detected": 0,
            "yolo_objects": detected_objects,
            "violation_detected": detected_violation,
            "violation_created": violation_created,
            "confidence": confidence,
            "reason": reason,
            "updated_score": updated_score,
        }
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
