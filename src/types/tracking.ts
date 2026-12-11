import type { JourneyHistoryEntry } from '@/types/journey';

export interface TrackPoint {
  id: number;
  latitude: number;
  longitude: number;
  speed_kmh: number | null;
  satellites: number | null;
  is_simulation: boolean;
  recorded_at: string;
  classification: 'unknown' | 'no_limit_available' | 'within_limit' | 'over_limit';
}

export interface SpeedStats {
  points: number;
  points_with_speed: number;
  max_speed_kmh: number | null;
  avg_speed_kmh: number | null;
  speed_limit_kmh: number | null;
}

export interface EnrichedTrack {
  journey_id: number;
  journey_status: string;
  driver_id: number;
  vehicle_id: number;
  speed_limit_kmh: number | null;
  speed_limit_source: string;
  stats: SpeedStats;
  points: TrackPoint[];
}

export type TrackWithJourney = EnrichedTrack & { journey: JourneyHistoryEntry };

export type SpeedClassification = TrackPoint['classification'];

export const CLASSIFICATION_LABEL: Record<SpeedClassification, { label: string; cls: string }> = {
  over_limit: { label: 'Over limit', cls: 'bg-red-50 text-red-600 border-red-200' },
  within_limit: { label: 'Within limit', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  no_limit_available: { label: 'No reliable limit', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  unknown: { label: 'No speed data', cls: 'bg-slate-100 text-slate-500 border-slate-200' },
};
