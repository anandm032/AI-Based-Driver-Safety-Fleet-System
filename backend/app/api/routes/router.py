"""Route registration. Each domain module adds its own router here."""

from fastapi import APIRouter

from app.api.routes import terminal, alerts, auth, drivers, health, journeys, sensors, vehicles, violations
from app.api.routes import camera as camera_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(alerts.router)
api_router.include_router(auth.router)
api_router.include_router(drivers.router)
api_router.include_router(vehicles.router)
api_router.include_router(journeys.router)
api_router.include_router(violations.router)
api_router.include_router(sensors.router)
api_router.include_router(camera_router.router)

api_router.include_router(terminal.router)
