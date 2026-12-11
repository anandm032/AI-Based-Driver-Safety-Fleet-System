# Driver Safety & Fleet Management System

Final-year B.Tech project: AI-based driver monitoring (camera + alcohol sensor), GPS tracking, safety scoring and fleet management.

**Stack:** React + Vite (frontend) · Python + FastAPI (backend) · YOLO + OpenCV (AI) · ESP32 + MQ-3 + NEO-6M (hardware) · SQLite now, PostgreSQL-ready schema.

> Honesty note: the MQ-3 is an alcohol-vapour *screening prototype*, not a certified breathalyser. Readings are recorded as screening statuses only — never as legal intoxication or BAC claims.

## Folder structure

```
backend/
  app/
    api/routes/      # FastAPI routers: health, drivers, vehicles, journeys, violations, sensors
    core/            # Config + logging (shared by every module)
    db/              # SQLAlchemy models, engine/session, schema init
    schemas/         # Pydantic request/response schemas (one per domain)
    services/        # Business rules and CRUD (drivers, vehicles, journeys, violations, screenings, GPS)
  scripts/           # simulate_esp32.py — device simulator runnable without hardware
  tests/             # Pytest suite: API contract + business-rule + HAL tests on isolated DB
  requirements.txt
  .env.example       # Copy to .env
  run.py             # uvicorn entrypoint
firmware/
  esp32_sensor_node/ # Arduino sketch speaking the HAL protocol (simulated sensors by default)
  README.md          # Wiring, pin config, power, calibration, serial protocol docs
src/
  components/layout/ # App shell: sidebar, header (with sign-out), navigation registry
  context/           # AuthContext: session restore, login/logout, role gating
  hooks/             # useBackendHealth (polls /api/health)
  lib/               # apiClient (token-aware), healthApi
  pages/             # Login, Drivers (registration + list), StatusPage, PlaceholderPage
  types/             # Shared TypeScript interfaces mirroring backend schemas
```

## Authentication (Phase 3)

- Login issues a JWT (configurable expiry via `JWT_EXPIRE_MINUTES`); passwords hashed with PBKDF2-SHA256 (600k iterations, random salt per user).
- Roles: `admin` (manage user accounts) > `fleet_manager` (register drivers/vehicles, run journeys) > `driver` (own profile only).
- Creating the first admin: user management endpoints require an admin, so bootstrap once with a short script:

```bash
cd backend
python -c "
from app.db import init_db
from app.services.user_service import create_user
from app.db.session import make_session_factory
init_db()
create_user(make_session_factory()(), 'admin', 'admin@fleet.local', 'change-me-now', 'admin')
"
```

## Running locally

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

- Health check: <http://127.0.0.1:8000/api/health>
- API docs (development only): <http://127.0.0.1:8000/docs>

### Frontend

```bash
npm install
npm run dev
```

The Vite dev server proxies `/api/*` to `http://127.0.0.1:8000`, so the header status pill turns green once the backend is up. Without the backend it shows "Backend offline" — expected behaviour, not a bug.

## Alcohol screening (Phase 7)

- **Honesty contract:** the MQ-3 is an alcohol-**vapour** sensor prototype. Every reading is stored in arbitrary ADC units with `is_simulation` flagged, and results are screening statuses (`pass` / `failed` / `inconclusive` / `not_completed`) — never BAC or legal claims.
- A **pass requires everything to go right**: sensor warm-up done, clean-air calibration recorded, at least `MQ3_MIN_SAMPLES` samples whose spread is within `MQ3_MAX_SAMPLE_SPREAD`, and the median delta over the calibrated baseline within `MQ3_THRESHOLD_DELTA`. Anything short of that is `inconclusive` or `not_completed`. A strongly elevated reading fails loudly even if the device wasn't ready.
- Two paths, both real: a manager can record a manual screening result, or press **Run device evaluation** — the backend streams genuine protocol frames from the simulated ESP32 (or a USB-serial board later), evaluates the median against the configured baseline, stores the raw reading plus human-readable reasons, and logs sensor events on the Hardware page.
- Effective thresholds are exposed at `GET /api/sensors/screening-config` and shown in the journey pre-checks panel. Tune them via `MQ3_*` environment keys in `backend/.env` (see `.env.example`).

### Tests

```bash
cd backend && pytest -v                        # backend contract + HAL tests
python scripts/simulate_esp32.py --duration 10 # ESP32 simulator end-to-end
npm run typecheck && npm run build             # frontend
```

## Phase roadmap

| Phase | Module |
|-------|--------|
| 1 ✅ | Project foundation — scaffold, config, logging, health checks |
| 2 ✅ | Database and backend architecture (models, schemas, CRUD, tests) |
| 3 ✅ | Driver management (auth with hashed passwords, role-based access, driver UI) |
| 4 ✅ | Vehicle management (registration, assignments, history, vehicle UI) |
| 5 ✅ | Journey management (lifecycle UI, screening gate, event timeline) |
| 6 ✅ | ESP32 hardware architecture (HAL, protocol, simulator, firmware skeleton) |
| 7 ✅ | Alcohol screening (MQ-3 prototype: device-driven evaluation, honest thresholds) |
| 8 ✅ | GPS and speed monitoring (journey tracks, honest speed handling, explicit-limit overspeed rule) |
| 9 ✅ | AI camera foundation (detector abstraction, confidence gating, pending/uncertain detections) |
| 10 | Driver behaviour detection |
| 11 | Alerts and real-time monitoring |
| 12 | Violation and scoring engine |
| 13 | Fleet manager dashboard |
| 14 | Reports and notifications |
| 15 | Consent-based safety sharing |
| 16 | Final integration and deployment |
