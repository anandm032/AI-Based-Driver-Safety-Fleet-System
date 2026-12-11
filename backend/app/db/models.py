"""SQLAlchemy models for the Driver Safety & Fleet Management System.

Conventions used across every table:
- Surrogate integer primary key named `id` plus a human-readable business
  identifier with a UNIQUE constraint (driver_code, vehicle_code, ...).
- snake_case table and column names.
- created_at/updated_at timestamps (naive UTC) for audit trails.
- Real foreign keys with explicit ondelete behaviour; cascade deletes only
  where child rows have no meaning without the parent (readings, events).
- String enums stored as VARCHAR with CHECK-friendly Python validation at
  the service layer (keeps SQLite and PostgreSQL behaviour identical).

Schema notes for PostgreSQL migration: nothing here is SQLite-specific.
For production Postgres, add native Enum types and proper indexes on the
foreign keys listed in init_db if desired.
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.utcnow()


# --------------------------------------------------------------------------
# Users (fleet managers / admins) - role-based access arrives in Phase 3+,
# the table exists now so other tables can reference it.
# --------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="fleet_manager")
    # fleet_manager | admin | driver
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("drivers.id"), nullable=True, unique=True)
    # Set only for driver-role accounts; links a login to its driver profile.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


# --------------------------------------------------------------------------
# Drivers
# --------------------------------------------------------------------------
class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # e.g. DRV-0001
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    license_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    license_expiry: Mapped[date] = mapped_column(Date, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")  # active | inactive | suspended
    total_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    vehicles: Mapped[list["VehicleAssignment"]] = relationship(back_populates="driver")
    journeys: Mapped[list["Journey"]] = relationship(back_populates="driver")
    violations: Mapped[list["Violation"]] = relationship(back_populates="driver")
    alcohol_sessions: Mapped[list["AlcoholScreening"]] = relationship(back_populates="driver")
    scores: Mapped[list["SafetyScore"]] = relationship(back_populates="driver")


# --------------------------------------------------------------------------
# Vehicles
# --------------------------------------------------------------------------
class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # e.g. VEH-0001
    registration_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    make: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    model_year: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="available")  # available | in_use | maintenance
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    drivers: Mapped[list["VehicleAssignment"]] = relationship(back_populates="vehicle")
    journeys: Mapped[list["Journey"]] = relationship(back_populates="vehicle")
    violations: Mapped[list["Violation"]] = relationship(back_populates="vehicle")


class VehicleAssignment(Base):
    """Links a driver to a vehicle over a date range. Conflict rule: a vehicle
    can have only one ACTIVE assignment at a time (checked in the service
    layer because partial indexes are not portable across both databases)."""

    __tablename__ = "vehicle_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False)
    assigned_from: Mapped[date] = mapped_column(Date, nullable=False)
    assigned_to: Mapped[date | None] = mapped_column(Date, nullable=True)  # NULL = still active
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    driver: Mapped[Driver] = relationship(back_populates="vehicles")
    vehicle: Mapped[Vehicle] = relationship(back_populates="drivers")


# --------------------------------------------------------------------------
# Journeys
# --------------------------------------------------------------------------
class Journey(Base):
    __tablename__ = "journeys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")
    # scheduled | pre_checks | in_progress | completed | aborted
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    start_location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    end_location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    driver: Mapped[Driver] = relationship(back_populates="journeys")
    vehicle: Mapped[Vehicle] = relationship(back_populates="journeys")
    violations: Mapped[list["Violation"]] = relationship(back_populates="journey")
    gps_points: Mapped[list["GpsReading"]] = relationship(back_populates="journey")
    alcohol_sessions: Mapped[list["AlcoholScreening"]] = relationship(back_populates="journey")
    events: Mapped[list["JourneyEvent"]] = relationship(back_populates="journey", cascade="all, delete-orphan")


class JourneyEvent(Base):
    """Append-only audit trail of journey lifecycle transitions and notable
    system events (sensor failures, incomplete data, manual overrides)."""

    __tablename__ = "journey_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    journey_id: Mapped[int] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    journey: Mapped[Journey] = relationship(back_populates="events")


# --------------------------------------------------------------------------
# Violations
# --------------------------------------------------------------------------
class Violation(Base):
    __tablename__ = "violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False)
    journey_id: Mapped[int | None] = mapped_column(ForeignKey("journeys.id"), nullable=True)
    violation_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # phone_usage | drowsiness | distraction | smoking | seatbelt | overspeed
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="minor")  # minor | major | critical
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    # pending | verified | rejected | uncertain  (temporal verification, Phase 10)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="system")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    driver: Mapped[Driver] = relationship(back_populates="violations")
    vehicle: Mapped[Vehicle] = relationship(back_populates="violations")
    journey: Mapped[Journey | None] = relationship(back_populates="violations")


# --------------------------------------------------------------------------
# Sensor readings
# --------------------------------------------------------------------------
class AlcoholScreening(Base):
    """One pre-journey alcohol screening session.

    Honesty contract: `raw_reading` is a prototype MQ-3 alcohol-VAPOUR
    value (arbitrary ADC units), never a BAC. `result` is a screening
    status, not a legal determination.
    """

    __tablename__ = "alcohol_screenings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    journey_id: Mapped[int | None] = mapped_column(ForeignKey("journeys.id"), nullable=True)
    device_id: Mapped[str] = mapped_column(String(50), nullable=False, default="simulated-esp32")
    is_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_reading: Mapped[float | None] = mapped_column(Float, nullable=True)
    result: Mapped[str] = mapped_column(String(20), nullable=False, default="not_completed")
    # pass | failed | inconclusive | not_completed
    warmup_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    calibrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    driver: Mapped[Driver] = relationship(back_populates="alcohol_sessions")
    journey: Mapped[Journey | None] = relationship(back_populates="alcohol_sessions")


class GpsReading(Base):
    __tablename__ = "gps_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    journey_id: Mapped[int] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)  # NULL = fix had no speed data
    satellites: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    journey: Mapped[Journey] = relationship(back_populates="gps_points")


class SensorEvent(Base):
    """Hardware health log: connections, disconnections, warm-ups, failures.
    Missing sensor data is logged here - it is never silently treated as a
    pass."""

    __tablename__ = "sensor_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[str] = mapped_column(String(50), nullable=False)
    sensor_type: Mapped[str] = mapped_column(String(30), nullable=False)  # mq3 | gps | camera | buzzer
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)  # connected | disconnected | warmup | failure | calibration
    is_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


# --------------------------------------------------------------------------
# Safety scores
# --------------------------------------------------------------------------
class SafetyScore(Base):
    """Point-in-time driver safety score with full explainability data.

    `component_breakdown` holds the JSON-serialisable per-category penalty
    detail so the UI can explain exactly how the score was derived.
    """

    __tablename__ = "safety_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    total_violations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    critical_flags: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # kept separate from score
    component_breakdown: Mapped[str] = mapped_column(Text, nullable=False, default="{}")  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    driver: Mapped[Driver] = relationship(back_populates="scores")


# --------------------------------------------------------------------------
# Owner Alerts
# --------------------------------------------------------------------------
class OwnerAlert(Base):
    __tablename__ = "owner_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False)
    journey_id: Mapped[int | None] = mapped_column(ForeignKey("journeys.id"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # pre_trip_alcohol_skipped | periodic_alcohol_missed | violation_detected
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="high")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

# Non-dialect-specific composite indexes are declared here so both SQLite
# and PostgreSQL pick them up at create_all time.
from sqlalchemy import Index  # noqa: E402

Index("ix_violations_driver_occurred", Violation.driver_id, Violation.occurred_at)
Index("ix_gps_journey_recorded", GpsReading.journey_id, GpsReading.recorded_at)
Index("ix_assignments_vehicle_active", VehicleAssignment.vehicle_id, VehicleAssignment.assigned_to)
Index("ix_journeys_driver_status", Journey.driver_id, Journey.status)
# Partial-unique-style guard for the one-active-assignment rule is enforced
# in the service layer (portable across SQLite/PostgreSQL).
