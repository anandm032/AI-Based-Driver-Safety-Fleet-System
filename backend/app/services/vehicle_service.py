"""Vehicle CRUD, assignment management and availability rules."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.assignment import AssignmentCreate, AssignmentEnd
from app.schemas.vehicle import VehicleCreate, VehicleUpdate
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_


# --------------------------------------------------------------------------
# Vehicle CRUD
# --------------------------------------------------------------------------
def get_by_id(db: Session, vehicle_id: int) -> models.Vehicle:
    vehicle = db.get(models.Vehicle, vehicle_id)
    if vehicle is None:
        raise NotFoundError("Vehicle", vehicle_id)
    return vehicle


def get_by_registration(db: Session, registration_number: str) -> models.Vehicle | None:
    return db.scalar(
        select(models.Vehicle).where(models.Vehicle.registration_number == registration_number.strip().upper())
    )


def list_vehicles(db: Session, status: str | None = None) -> list[models.Vehicle]:
    stmt = select(models.Vehicle).order_by(models.Vehicle.id)
    if status:
        stmt = stmt.where(models.Vehicle.status == status)
    return list(db.scalars(stmt))


def create_vehicle(db: Session, payload: VehicleCreate) -> models.Vehicle:
    registration = payload.registration_number.strip().upper()
    if get_by_registration(db, registration) is not None:
        raise ConflictError(f"A vehicle with registration '{registration}' already exists")

    next_seq = (db.scalar(select(models.Vehicle.id).order_by(models.Vehicle.id.desc()).limit(1)) or 0) + 1
    vehicle = models.Vehicle(
        vehicle_code=f"VEH-{next_seq:04d}",
        registration_number=registration,
        make=payload.make.strip(),
        model=payload.model.strip(),
        model_year=payload.model_year,
        status=payload.status,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def update_vehicle(db: Session, vehicle_id: int, payload: VehicleUpdate) -> models.Vehicle:
    vehicle = get_by_id(db, vehicle_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(vehicle, field, value)
    db.commit()
    db.refresh(vehicle)
    return vehicle


# --------------------------------------------------------------------------
# Driver-vehicle assignment
# --------------------------------------------------------------------------
def _open_assignment(db: Session, vehicle_id: int) -> models.VehicleAssignment | None:
    return db.scalar(
        select(models.VehicleAssignment)
        .where(models.VehicleAssignment.vehicle_id == vehicle_id)
        .where(models.VehicleAssignment.assigned_to.is_(None))
    )


def assign_driver(db: Session, payload: AssignmentCreate) -> models.VehicleAssignment:
    driver = db.get(models.Driver, payload.driver_id)
    if driver is None:
        raise NotFoundError("Driver", payload.driver_id)
    if driver.status != "active":
        raise ValidationError_(f"Driver {driver.driver_code} is not active (status: {driver.status})")

    vehicle = get_by_id(db, payload.vehicle_id)
    if vehicle.status == "maintenance":
        raise ValidationError_(f"Vehicle {vehicle.vehicle_code} is under maintenance and cannot be assigned")

    if _open_assignment(db, payload.vehicle_id) is not None:
        raise ConflictError(
            f"Vehicle {vehicle.vehicle_code} already has an active driver assignment. End it first."
        )

    assignment = models.VehicleAssignment(
        driver_id=payload.driver_id,
        vehicle_id=payload.vehicle_id,
        assigned_from=payload.assigned_from,
        notes=payload.notes,
    )
    vehicle.status = "in_use"
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


def end_assignment(db: Session, assignment_id: int, payload: AssignmentEnd) -> models.VehicleAssignment:
    assignment = db.get(models.VehicleAssignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Assignment", assignment_id)
    if assignment.assigned_to is not None:
        raise InvalidTransitionError("Assignment is already closed")
    if payload.assigned_to < assignment.assigned_from:
        raise ValidationError_("assigned_to cannot be before assigned_from")

    assignment.assigned_to = payload.assigned_to
    vehicle = get_by_id(db, assignment.vehicle_id)
    if vehicle.status == "in_use":
        vehicle.status = "available"
    db.commit()
    db.refresh(assignment)
    return assignment


def list_assignments(db: Session, vehicle_id: int | None = None, driver_id: int | None = None,
                     active_only: bool = False) -> list[models.VehicleAssignment]:
    stmt = select(models.VehicleAssignment).order_by(models.VehicleAssignment.id.desc())
    if vehicle_id is not None:
        stmt = stmt.where(models.VehicleAssignment.vehicle_id == vehicle_id)
    if driver_id is not None:
        stmt = stmt.where(models.VehicleAssignment.driver_id == driver_id)
    if active_only:
        stmt = stmt.where(models.VehicleAssignment.assigned_to.is_(None))
    return list(db.scalars(stmt))


def assignment_history_entry(assignment: models.VehicleAssignment) -> dict:
    """An assignment row enriched with display names - the UI shows codes and
    names, not bare foreign keys."""
    driver = assignment.driver
    vehicle = assignment.vehicle
    return {
        "id": assignment.id,
        "driver_id": assignment.driver_id,
        "vehicle_id": assignment.vehicle_id,
        "driver_code": driver.driver_code if driver else None,
        "driver_name": driver.full_name if driver else None,
        "vehicle_code": vehicle.vehicle_code if vehicle else None,
        "vehicle_registration": vehicle.registration_number if vehicle else None,
        "assigned_from": assignment.assigned_from,
        "assigned_to": assignment.assigned_to,
        "notes": assignment.notes,
        "created_at": assignment.created_at,
    }


def assignment_history(db: Session, vehicle_id: int | None = None,
                       driver_id: int | None = None) -> list[dict]:
    """Full history (open + closed), newest first, enriched for display."""
    assignments = list_assignments(db, vehicle_id=vehicle_id, driver_id=driver_id)
    return [assignment_history_entry(a) for a in assignments]
