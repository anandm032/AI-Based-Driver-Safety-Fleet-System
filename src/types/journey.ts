export type JourneyStatus = 'scheduled' | 'pre_checks' | 'in_progress' | 'completed' | 'aborted';

export interface Journey {
  id: number;
  driver_id: number;
  vehicle_id: number;
  status: JourneyStatus;
  started_at: string | null;
  ended_at: string | null;
  start_location: string;
  end_location: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface JourneyHistoryEntry extends Journey {
  driver_code: string | null;
  driver_name: string | null;
  vehicle_code: string | null;
  vehicle_registration: string | null;
  latest_screening_id: number | null;
  latest_screening_result: 'pass' | 'failed' | 'inconclusive' | 'not_completed' | null;
  latest_screening_is_simulation: boolean | null;
}

export interface JourneyEvent {
  id: number;
  journey_id: number;
  event_type: string;
  detail: string;
  created_at: string;
}

export interface GpsReading {
  id: number;
  journey_id: number;
  latitude: number;
  longitude: number;
  speed_kmh: number | null;
  satellites: number | null;
  is_simulation: boolean;
  recorded_at: string;
}

export interface AlcoholScreening {
  id: number;
  driver_id: number;
  journey_id: number | null;
  device_id: string;
  is_simulation: boolean;
  raw_reading: number | null;
  result: 'pass' | 'failed' | 'inconclusive' | 'not_completed';
  warmup_ok: boolean;
  calibrated: boolean;
  sample_count: number;
  notes: string;
  created_at: string;
}
