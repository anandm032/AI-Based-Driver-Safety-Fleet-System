"""CRUD service layer.

Services own all business rules and database queries; routers stay thin.
Each function takes a Session explicitly - no module-level state.
"""

from app.services import (
    camera_service,
    driver_service,
    gps_service,
    journey_service,
    screening_device_service,
    screening_evaluator,
    screening_service,
    tracking_service,
    user_service,
    vehicle_service,
    violation_service,
)

__all__ = [
    "camera_service",
    "driver_service",
    "gps_service",
    "journey_service",
    "screening_device_service",
    "screening_evaluator",
    "screening_service",
    "tracking_service",
    "user_service",
    "vehicle_service",
    "violation_service",
]
