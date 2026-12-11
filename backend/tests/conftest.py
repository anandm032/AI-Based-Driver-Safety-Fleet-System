"""Test fixtures: isolated in-memory database + seeded admin account and
token factory for authenticated requests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db import session as db_session


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@pytest.fixture(autouse=True)
def patched_engine(engine, monkeypatch):
    """Point the app at the isolated engine for every test."""
    monkeypatch.setattr(db_session, "_engine", engine)
    yield


@pytest.fixture
def client(engine, db_session_factory) -> TestClient:
    from app.main import app
    from app.db import models

    with db_session_factory() as db:
        if db.get(models.User, 1) is None:
            db.add(
                models.User(
                    username="admin",
                    email="admin@fleet.local",
                    password_hash=hash_password("admin-password"),
                    role="admin",
                )
            )
            db.commit()

    return TestClient(app)


@pytest.fixture
def auth_headers(client) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"username": "admin", "password": "admin-password"})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def driver_and_vehicle(client, auth_headers) -> dict:
    """An active driver assigned to an available vehicle (ready for journeys)."""
    driver = client.post(
        "/api/drivers",
        json={
            "full_name": "Test Driver",
            "license_number": "LIC-TEST-1",
            "license_expiry": "2030-01-01",
            "phone": "+911234567890",
        },
        headers=auth_headers,
    ).json()
    vehicle = client.post(
        "/api/vehicles",
        json={
            "registration_number": "TEST01",
            "make": "Tata",
            "model": "Ace",
            "model_year": 2022,
        },
        headers=auth_headers,
    ).json()
    client.post(
        "/api/vehicles/assignments",
        json={"driver_id": driver["id"], "vehicle_id": vehicle["id"], "assigned_from": "2026-01-01"},
        headers=auth_headers,
    )
    return {"driver": driver, "vehicle": vehicle}
