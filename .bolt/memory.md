# Project memory

## Product intent & audience

- Final-year B.Tech project: AI-Based Intelligent Driver Safety Monitoring and Fleet Management System — AI computer vision, IoT (ESP32 + MQ-3), GPS tracking, React dashboard, real-time explainable safety scoring.
- Core flows: driver/vehicle registration + auth, pre-journey alcohol screening, in-cabin AI camera detection (phone, drowsiness, distraction, smoking, seatbelt), GPS/speed monitoring, alerts, violation logging, safety scoring, fleet manager dashboard, reports, consent-based sharing.
- Audience: academic evaluators + simulated fleet managers/drivers; must be a real modular engineering project, not a demo dashboard.
- 16-phase plan; one phase at a time with the mandatory per-phase output format; never jump ahead. Phases 1–9 complete. Next: Phase 10 — driver behaviour detection (temporal verification, real YOLO training path).

## Brand personality & voice

- Professional, safety-critical, honest engineering tone; no overstated claims.
- Honesty is a hard requirement: MQ-3 readings are prototype alcohol-vapour screening only (no BAC/legal claims); missing sensor data ≠ safe driving (NULL, never zero); uncertain AI detections logged with confidence/verification status; overspeed claimed only with an explicit configured limit (labelled project config).

## Visual design & UX direction

- React + Vite + TypeScript, Tailwind, lucide-react; Recharts for analytics; fleet dashboard + driver-facing views.
- Shell: sidebar navigation with slot + phase badge per module, header status pill polling `/api/health` every 10 s, teal palette in `tailwind.config.js`, Project Status page with 16-phase roadmap, auth-aware header, styled login page.
- Page pattern: searchable table + registration form + deactivate action, role-aware controls; managers-only actions gated in UI.
- Journeys page: creation dropdown limited to active assignments; amber pre-checks panel via `ScreeningPanel.tsx`; Start blocked until latest screening is `pass`. Expandable event timeline; newest-first history with result/status badges.
- Hardware page: sensor event log with per-sensor filter; Simulated vs Live badge on every row.
- GPS page: journey picker, summary stat cards, honest no-data banner, simulated-fix stepper, track table with classification badges (`within_limit` / `over_limit` / `no_limit_available` / `unknown`) and "simulated" tags.
- AI Camera page (Phase 9): threshold display from live config, "Process simulated frame" stepper showing pending + uncertain paths, detections table with severity, confidence, and Confirm/Reject review actions (managers).
- Distinct visual treatment for violation severity, safety scores, and simulation vs live hardware (simulation always clearly labeled). Status pill green only on real backend response; `ECONNREFUSED 127.0.0.1:8000` proxy noise in preview is expected.
- (Per `.bolt/prompt`: JSX + Tailwind + lucide-react only; `@/` path alias; production-quality, non-cookie-cutter designs.)

## Decisions, constraints & rationale

- Stack: React/Vite frontend (port 5173, dev proxy `/api/*` → FastAPI on 8000); Python FastAPI backend (written to repo, not runnable in preview; sandbox has no pip — pytest runs locally).
- Backend foundation: app factory, env config, logging, CORS, pytest; SQLAlchemy models + Pydantic + CRUD/service layer; SQLite default, PostgreSQL-portable via `DATABASE_URL` only. JWT auth + PBKDF2-SHA256 (600k iters); roles admin → fleet_manager → driver; unique auto IDs (`DRV-0001`); soft-delete; all routers except `/api/health` require token.
- Journeys require active assignment; illegal lifecycle transitions surface backend error explanations.
- ESP32 HAL (Phase 6): newline-delimited JSON protocol, strict validation; simulation loopback now, pyserial lazy, Wi-Fi deferred; stale detection; missing readings → "no data". `scripts/simulate_esp32.py`, firmware skeleton.
- Alcohol screening (Phase 7): pure evaluator (median-of-samples vs calibrated baseline + threshold delta, gated on warm-up/calibration/sample count/stability); device-driven immutable evaluation (422 on re-evaluation); config keys `MQ3_*` in ADC units; screenings store raw vapour readings + `is_simulation`.
- GPS/speed (Phase 8): per-journey track ingestion gated on journey started; per-point classification; overspeed auto-violation only with speed data AND explicit limit (limit written into violation description + journey event); speeds > 300 km/h rejected (422); `DEFAULT_SPEED_LIMIT_KMH` unset by default. Files: `tracking_service.py`, `GpsPage.tsx`, `types/tracking.ts`.
- AI Camera (Phase 9):
  - Top-level `ai/camera/`: `YoloDetector` honestly refuses without ultralytics/weights (never fakes inference); `SimulatedCamera` produces realistic confidence spread straddling the gate.
  - `camera_service.py` confidence gating: ≥ threshold → violation with `verification_status='pending'` (never auto-confirmed); < threshold → `uncertain`, raises nothing.
  - Camera runs only for started journeys; `overspeed` refused as camera type; each run logged as `camera_run` audit event with per-detection detail.
  - Endpoints: `GET /api/camera/config` (any signed-in), `POST /api/camera/runs` (managers; ≤100 frame detections). No DB changes — detections stored as camera-sourced violations per Phase 2 schema.
  - Config: `CAMERA_CONFIDENCE_THRESHOLD`, `CAMERA_TEMPORAL_WINDOW`, `CAMERA_WEIGHTS_PATH`.
  - Files: `ai/camera/`, `camera_service.py`, `schemas/camera.py`, `routes/camera.py`, `test_camera_api.py`, `CameraPage.tsx`, `types/camera.ts`, `types/violation.ts`; modified `config.py`, `.env.example`, `router.py`, `apiClient.ts` (`cameraConfig`, `processCameraRun`, `violationApi`), `App.tsx`, README.
  - Common errors: 422 pre-start / invalid camera type; `RuntimeError` from `YoloDetector` until Phase 10 weights.
- Schema rules: integer PK + unique business codes + audit timestamps; one active driver per vehicle; violations start `pending`; audit/sensor-failure event tables; safety scores keep critical flags separate with JSON explainability.
- Dual-mode architecture: preview mode (React + demoable flows) vs. full mode (`backend/`, `ai/`, `firmware/`) sharing schema/API contracts.
- Safety/reliability: temporal verification for AI detections, sensor-failure logging, explainable scoring, role-based access, audit logs, consent for external sharing, alert dedup.

## Open questions & assumptions

- Resolved: Phase 9 (AI camera foundation) complete; next is Phase 10 — driver behaviour detection, awaiting user go-ahead.
- Assumption: camera AI and serial hardware run only on the user's local machine, never in preview.
- Assumption: YOLO weights and ESP32 hardware acquired later; simulation paths fully functional independently.