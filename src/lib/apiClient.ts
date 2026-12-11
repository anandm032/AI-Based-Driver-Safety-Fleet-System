import type { AuthTokenResponse, User } from '@/types/auth';
import type { Driver, DriverCreateInput } from '@/types/driver';
import type { Assignment, AssignmentHistoryEntry, Vehicle, VehicleCreateInput } from '@/types/vehicle';
import type { Journey, JourneyEvent, JourneyHistoryEntry, AlcoholScreening, GpsReading } from '@/types/journey';
import type { SensorEvent } from '@/types/sensor';
import type { EnrichedTrack } from '@/types/tracking';
import type { CameraConfigInfo, CameraRunResult } from '@/types/camera';
import type { Violation } from '@/types/violation';

export interface ScreeningConfigInfo {
  baseline_raw: number;
  threshold_delta: number;
  warmup_seconds: number;
  min_samples: number;
  max_sample_spread: number;
  note: string;
}

export const API_BASE_URL = '/api';

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE';

const TOKEN_KEY = 'dsfms_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null) {
  if (token === null) {
    localStorage.removeItem(TOKEN_KEY);
  } else {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

interface RequestOptions {
  method?: Method;
  body?: unknown;
  signal?: AbortSignal;
  auth?: boolean; // default true: attach the stored token when present
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, auth = true } = options;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const token = auth ? getStoredToken() : null;
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    signal,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    let detail = `${method} ${path} failed with ${response.status}`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === 'string') detail = payload.detail;
    } catch {
      // keep default detail
    }
    if (response.status === 401 && auth) setStoredToken(null);
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// ---- Typed API surface (grows per phase) ----
export const authApi = {
  login: (username: string, password: string) =>
    apiRequest<AuthTokenResponse>('/auth/login', { method: 'POST', body: { username, password }, auth: false }),
  me: () => apiRequest<User>('/auth/me'),
  logout: () => setStoredToken(null),
};

export const driverApi = {
  list: () => apiRequest<Driver[]>('/drivers'),
  create: (payload: DriverCreateInput) =>
    apiRequest<Driver>('/drivers', { method: 'POST', body: payload }),
  update: (id: number, payload: Partial<DriverCreateInput>) =>
    apiRequest<Driver>(`/drivers/${id}`, { method: 'PATCH', body: payload }),
  deactivate: (id: number) => apiRequest<void>(`/drivers/${id}`, { method: 'DELETE' }),
  lookup: (params: { driver_id?: number; driver_code?: string; license_number?: string }) => {
    const search = new URLSearchParams();
    if (params.driver_id !== undefined) search.set('driver_id', String(params.driver_id));
    if (params.driver_code) search.set('driver_code', params.driver_code);
    if (params.license_number) search.set('license_number', params.license_number);
    return apiRequest<{
      driver_id: number;
      driver_code: string;
      full_name: string;
      license_number: string;
      license_expiry: string;
      status: string;
      current_score: number;
      total_km: number;
      critical_flags: number;
      score_breakdown: Record<string, number>;
      past_12_months_violations_count: number;
      past_12_months_violations: Array<{
        id: number;
        violation_type: string;
        severity: string;
        verification_status: string;
        occurred_at: string;
      }>;
      total_archived_violations: number;
    }>(`/drivers/lookup?${search.toString()}`);
  },
};

export const vehicleApi = {
  list: () => apiRequest<Vehicle[]>('/vehicles'),
  create: (payload: VehicleCreateInput) =>
    apiRequest<Vehicle>('/vehicles', { method: 'POST', body: payload }),
  update: (id: number, payload: Partial<VehicleCreateInput> & { status?: string }) =>
    apiRequest<Vehicle>(`/vehicles/${id}`, { method: 'PATCH', body: payload }),
  listAssignments: (params?: { active_only?: boolean; vehicle_id?: number }) => {
    const search = new URLSearchParams();
    if (params?.active_only) search.set('active_only', 'true');
    if (params?.vehicle_id) search.set('vehicle_id', String(params.vehicle_id));
    const qs = search.toString();
    return apiRequest<Assignment[]>(`/vehicles/assignments${qs ? `?${qs}` : ''}`);
  },
  assignDriver: (payload: { driver_id: number; vehicle_id: number; assigned_from: string; notes?: string }) =>
    apiRequest<Assignment>('/vehicles/assignments', { method: 'POST', body: payload }),
  endAssignment: (id: number, assigned_to: string) =>
    apiRequest<Assignment>(`/vehicles/assignments/${id}/end`, {
      method: 'POST',
      body: { assigned_to },
    }),
  assignmentHistory: (params?: { vehicle_id?: number; driver_id?: number }) => {
    const search = new URLSearchParams();
    if (params?.vehicle_id) search.set('vehicle_id', String(params.vehicle_id));
    if (params?.driver_id) search.set('driver_id', String(params.driver_id));
    const qs = search.toString();
    return apiRequest<AssignmentHistoryEntry[]>(`/vehicles/assignments/history${qs ? `?${qs}` : ''}`);
  },
};

export const journeyApi = {
  list: () => apiRequest<Journey[]>('/journeys'),
  create: (payload: { driver_id: number; vehicle_id: number; start_location?: string }) =>
    apiRequest<Journey>('/journeys', { method: 'POST', body: payload }),
  history: (params?: { driver_id?: number; vehicle_id?: number }) => {
    const search = new URLSearchParams();
    if (params?.driver_id) search.set('driver_id', String(params.driver_id));
    if (params?.vehicle_id) search.set('vehicle_id', String(params.vehicle_id));
    const qs = search.toString();
    return apiRequest<JourneyHistoryEntry[]>(`/journeys/history${qs ? `?${qs}` : ''}`);
  },
  startPreChecks: (id: number) =>
    apiRequest<Journey>(`/journeys/${id}/pre-checks`, { method: 'POST', body: {} }),
  start: (id: number, startLocation?: string) =>
    apiRequest<Journey>(`/journeys/${id}/start`, { method: 'POST', body: { start_location: startLocation ?? '' } }),
  end: (id: number, endLocation: string, status: 'completed' | 'aborted' = 'completed') =>
    apiRequest<Journey>(`/journeys/${id}/end`, { method: 'POST', body: { end_location: endLocation, status } }),
  events: (id: number) => apiRequest<JourneyEvent[]>(`/journeys/${id}/events`),
  checkPeriodicAlcohol: () =>
    apiRequest<{ alerts_created: number; alert_ids: number[] }>('/journeys/check-periodic-alcohol', {
      method: 'POST',
      body: {},
    }),
};

export const screeningApi = {
  create: (payload: { driver_id: number; journey_id?: number; device_id?: string; is_simulation?: boolean }) =>
    apiRequest<AlcoholScreening>('/sensors/alcohol-screenings', { method: 'POST', body: payload }),
  submitResult: (
    id: number,
    payload: {
      raw_reading?: number | null;
      result: 'pass' | 'failed' | 'inconclusive' | 'not_completed';
      warmup_ok?: boolean;
      calibrated?: boolean;
      sample_count?: number;
      notes?: string;
    },
  ) => apiRequest<AlcoholScreening>(`/sensors/alcohol-screenings/${id}/result`, { method: 'POST', body: payload }),
};

export const sensorApi = {
  listSensorEvents: (sensorType?: string) =>
    apiRequest<SensorEvent[]>(
      `/sensors/sensor-events${sensorType ? `?sensor_type=${sensorType}` : ''}`,
    ),
  listScreeningConfig: () =>
    apiRequest<ScreeningConfigInfo>('/sensors/screening-config'),
  evaluateScreening: (id: number) =>
    apiRequest<AlcoholScreening>(`/sensors/alcohol-screenings/${id}/evaluate`, { method: 'POST', body: {} }),
  ingestTrackPoint: (
    journeyId: number,
    payload: { latitude: number; longitude: number; speed_kmh?: number | null; satellites?: number | null; is_simulation?: boolean; speed_limit_kmh?: number | null },
  ) => apiRequest<GpsReading>(`/sensors/journeys/${journeyId}/track`, { method: 'POST', body: payload }),
  enrichedTrack: (journeyId: number) =>
    apiRequest<EnrichedTrack>(`/sensors/journeys/${journeyId}/track/enriched`),
  cameraConfig: () => apiRequest<CameraConfigInfo>('/camera/config'),
  processCameraRun: (payload: {
    journey_id: number;
    detections: Array<{ violation_type: string; confidence: number; frame_id: string }>;
    device_id?: string;
    is_simulation?: boolean;
  }) => apiRequest<CameraRunResult>('/camera/runs', { method: 'POST', body: payload }),
};

export const violationApi = {
  list: (params?: { driver_id?: number; journey_id?: number; source?: string }) => {
    const search = new URLSearchParams();
    if (params?.driver_id) search.set('driver_id', String(params.driver_id));
    if (params?.journey_id) search.set('journey_id', String(params.journey_id));
    if (params?.source) search.set('source', params.source);
    const qs = search.toString();
    return apiRequest<Violation[]>(`/violations${qs ? `?${qs}` : ''}`);
  },
  verify: (id: number, payload: { verification_status?: string; description?: string }) =>
    apiRequest<Violation>(`/violations/${id}`, { method: 'PATCH', body: payload }),
};


export interface OwnerAlertItem {
  id: number;
  driver_id: number;
  vehicle_id: number;
  journey_id: number | null;
  alert_type: string;
  severity: string;
  message: string;
  acknowledged: boolean;
  created_at: string;
}

export const alertApi = {
  list: (unacknowledgedOnly = false) =>
    apiRequest<OwnerAlertItem[]>(`/alerts${unacknowledgedOnly ? '?unacknowledged_only=true' : ''}`),
  acknowledge: (id: number) =>
    apiRequest<OwnerAlertItem>(`/alerts/${id}/acknowledge`, { method: 'POST', body: {} }),
};
