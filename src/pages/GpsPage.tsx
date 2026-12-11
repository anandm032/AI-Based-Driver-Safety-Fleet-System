import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Gauge,
  Loader2,
  MapPin,
  Navigation,
  Play,
  RefreshCw,
  Satellite,
  ShieldAlert,
} from 'lucide-react';
import { journeyApi, sensorApi } from '@/lib/apiClient';
import type { JourneyHistoryEntry } from '@/types/journey';
import type { TrackPoint, TrackWithJourney } from '@/types/tracking';
import { CLASSIFICATION_LABEL } from '@/types/tracking';
import { useAuth } from '@/context/AuthContext';

const inputCls =
  'block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none';

/** Deterministic simulated GPS walk so a demo run is reproducible. */
const SIMULATED_WALK: Array<{ lat: number; lng: number; speed: number | null }> = [
  { lat: 17.4412, lng: 78.3612, speed: 32 },
  { lat: 17.4431, lng: 78.3654, speed: 48 },
  { lat: 17.4455, lng: 78.3701, speed: 96 },   // bursts past the demo limit
  { lat: 17.4478, lng: 78.3749, speed: null }, // fix without speed data
  { lat: 17.4496, lng: 78.3792, speed: 61 },
  { lat: 17.4520, lng: 78.3833, speed: 55 },
];

const DEMO_LIMIT = 80;

function StatCard({ label, value, hint, tone = 'slate' }: {
  label: string;
  value: string;
  hint?: string;
  tone?: 'slate' | 'red' | 'emerald' | 'amber';
}) {
  const tones = {
    slate: 'border-slate-200 bg-white text-slate-900',
    red: 'border-red-200 bg-red-50 text-red-700',
    emerald: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    amber: 'border-amber-200 bg-amber-50 text-amber-700',
  };
  return (
    <div className={`rounded-xl border p-4 ${tones[tone]}`}>
      <p className="text-xs font-medium uppercase tracking-wide opacity-70">{label}</p>
      <p className="mt-1 text-xl font-semibold leading-tight">{value}</p>
      {hint && <p className="mt-1 text-xs opacity-70">{hint}</p>}
    </div>
  );
}

function PointRow({ point, limit }: { point: TrackPoint; limit: number | null }) {
  const badge = CLASSIFICATION_LABEL[point.classification];
  const isOver = point.classification === 'over_limit';
  return (
    <tr className={isOver ? 'bg-red-50/60' : undefined}>
      <td className="px-4 py-2 font-mono text-xs text-slate-500">
        {new Date(point.recorded_at + 'Z').toLocaleTimeString()}
      </td>
      <td className="px-4 py-2 font-mono text-xs text-slate-600">
        {point.latitude.toFixed(5)}, {point.longitude.toFixed(5)}
      </td>
      <td className="px-4 py-2 text-sm font-medium text-slate-900">
        {point.speed_kmh === null ? (
          <span className="text-slate-400">no data</span>
        ) : (
          <>
            {point.speed_kmh.toFixed(0)} <span className="text-xs font-normal text-slate-400">km/h</span>
          </>
        )}
      </td>
      <td className="px-4 py-2 text-xs text-slate-500">
        {point.speed_kmh !== null && limit !== null ? `limit ${limit}` :
          point.speed_kmh !== null ? 'no reliable limit' : '—'}
      </td>
      <td className="px-4 py-2">
        <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${badge.cls}`}>
          {isOver && <ShieldAlert className="h-3 w-3" />}
          {badge.label}
        </span>
        {point.is_simulation && (
          <span className="ml-1 rounded bg-slate-100 px-1 py-0.5 text-[10px] uppercase text-slate-400">
            simulated
          </span>
        )}
      </td>
      <td className="px-4 py-2 text-xs text-slate-500">
        {point.satellites === null ? '—' : `${point.satellites} sats`}
      </td>
    </tr>
  );
}

export function GpsPage() {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [journeys, setJourneys] = useState<JourneyHistoryEntry[]>([]);
  const [selectedId, setSelectedId] = useState<number | ''>('');
  const [track, setTrack] = useState<TrackWithJourney | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [walkIndex, setWalkIndex] = useState(0);

  const loadJourneys = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const history = await journeyApi.history();
      setJourneys(history);
      setSelectedId((current) => {
        if (current !== '' && history.some((j) => j.id === current)) return current;
        const preferred = history.find((j) => j.status === 'in_progress') ?? history[0];
        return preferred ? preferred.id : '';
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load journeys');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadJourneys();
  }, [loadJourneys]);

  const loadTrack = useCallback(async (journeyId: number) => {
    setBusy(true);
    setError(null);
    try {
      const enriched = await sensorApi.enrichedTrack(journeyId);
      const journey = journeys.find((j) => j.id === journeyId) ?? null;
      setTrack(journey ? { ...enriched, journey } : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load track');
      setTrack(null);
    } finally {
      setBusy(false);
    }
  }, [journeys]);

  useEffect(() => {
    if (selectedId !== '') {
      loadTrack(selectedId);
    } else {
      setTrack(null);
    }
  }, [selectedId, loadTrack]);

  const pushSimulatedPoint = async () => {
    if (selectedId === '' || !track) return;
    const step = SIMULATED_WALK[walkIndex % SIMULATED_WALK.length];
    setBusy(true);
    setError(null);
    try {
      await sensorApi.ingestTrackPoint(selectedId, {
        latitude: step.lat,
        longitude: step.lng,
        speed_kmh: step.speed,
        satellites: 9,
        is_simulation: true,
        // The demo limit is an explicitly configured project-wide aid, not a
        // legal limit. Omitting it would classify as 'no reliable limit'.
        speed_limit_kmh: DEMO_LIMIT,
      });
      setWalkIndex((i) => i + 1);
      await loadTrack(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ingest failed');
    } finally {
      setBusy(false);
    }
  };

  const resetWalk = () => setWalkIndex(0);

  const selected = journeys.find((j) => j.id === selectedId);
  const canIngest = canManage && track?.journey_status === 'in_progress';

  const overCount = useMemo(
    () => track?.points.filter((p) => p.classification === 'over_limit').length ?? 0,
    [track],
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading tracking…
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">GPS Tracking</h1>
          <p className="text-sm text-slate-500">
            Journey tracks with honest speed handling — missing speed data stays missing, and
            overspeed is only claimed against an explicit, reliable limit.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => { resetWalk(); setSelectedId(e.target.value === '' ? '' : Number(e.target.value)); }}
            className="w-72 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
          >
            <option value="">Select a journey…</option>
            {journeys.map((j) => (
              <option key={j.id} value={j.id}>
                #{j.id} · {j.driver_name} · {j.vehicle_registration} ({j.status})
              </option>
            ))}
          </select>
          <button
            onClick={() => selectedId !== '' && loadTrack(selectedId)}
            disabled={busy || selectedId === ''}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={`h-4 w-4 ${busy ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700" role="alert">
          {error} — make sure the backend is running, then retry.
        </div>
      )}

      {!track && !error && (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-400">
          {journeys.length === 0
            ? 'No journeys yet — create one on the Journeys page first.'
            : 'Select a journey to view its track.'}
        </div>
      )}

      {track && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Recorded points"
              value={String(track.stats.points)}
              hint={`${track.stats.points_with_speed} with speed data`}
            />
            <StatCard
              label="Max speed"
              value={track.stats.max_speed_kmh === null ? 'no data' : `${track.stats.max_speed_kmh.toFixed(0)} km/h`}
              hint={track.stats.max_speed_kmh === null ? 'no fix carried speed' : undefined}
            />
            <StatCard
              label="Avg speed"
              value={track.stats.avg_speed_kmh === null ? 'no data' : `${track.stats.avg_speed_kmh.toFixed(0)} km/h`}
              hint={track.stats.avg_speed_kmh === null ? 'of points with speed' : 'over points with speed'}
            />
            <StatCard
              label="Over-limit points"
              value={String(overCount)}
              tone={overCount > 0 ? 'red' : 'emerald'}
              hint={
                track.speed_limit_kmh === null
                  ? 'no reliable limit configured — overspeed is never claimed'
                  : `against explicit limit ${track.speed_limit_kmh} km/h`
              }
            />
          </div>

          {track.stats.points_with_speed < track.stats.points && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700">
              <ShieldAlert className="mr-2 inline h-4 w-4" />
              {track.stats.points - track.stats.points_with_speed} point(s) had no speed data.
              They are stored as "no data" — never treated as zero or as safe driving.
            </div>
          )}

          {canManage && (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-sm font-medium text-slate-900">Simulate a device fix</p>
              <p className="mt-1 text-xs text-slate-500">
                Streams the next point of a deterministic simulated GPS walk into this journey
                (labelled simulated everywhere). One step exceeds the {DEMO_LIMIT} km/h demo limit
                to show the overspeed path; one step omits speed to show honest no-data handling.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button
                  onClick={pushSimulatedPoint}
                  disabled={!canIngest || busy}
                  className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  Push next fix
                </button>
                {!canIngest && (
                  <span className="text-xs text-amber-600">
                    Tracking ingestion needs a journey that is in progress.
                  </span>
                )}
              </div>
            </div>
          )}

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-3">
              <Navigation className="h-4 w-4 text-brand-600" />
              <p className="text-sm font-semibold text-slate-900">
                Journey #{track.journey_id} track
              </p>
              {track.journey && (
                <span className="text-xs text-slate-400">
                  {track.journey.driver_name} · {track.journey.vehicle_registration}
                </span>
              )}
              {track.speed_limit_kmh !== null ? (
                <span className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                  <Gauge className="h-3.5 w-3.5" /> limit {track.speed_limit_kmh} km/h
                  <span className="rounded bg-slate-100 px-1 py-0.5 text-[10px] uppercase text-slate-400">
                    project config
                  </span>
                </span>
              ) : (
                <span className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-amber-600">
                  <Gauge className="h-3.5 w-3.5" /> no speed limit configured — overspeed not evaluated
                </span>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-2 font-medium">Time</th>
                    <th className="px-4 py-2 font-medium">Coordinates</th>
                    <th className="px-4 py-2 font-medium">Speed</th>
                    <th className="px-4 py-2 font-medium">Basis</th>
                    <th className="px-4 py-2 font-medium">Classification</th>
                    <th className="px-4 py-2 font-medium">Fix</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {track.points.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-400">
                        No GPS points recorded for this journey yet.
                      </td>
                    </tr>
                  ) : (
                    [...track.points].reverse().map((p) => <PointRow key={p.id} point={p} limit={track.speed_limit_kmh} />)
                  )}
                </tbody>
              </table>
            </div>
            {track.points.length > 0 && (
              <div className="border-t border-slate-100 px-4 py-2 text-xs text-slate-400">
                Newest first · {track.points.length} point(s) ·
                <Satellite className="mx-1 inline h-3 w-3" />
                from {track.points[0].latitude.toFixed(4)}, {track.points[0].longitude.toFixed(4)}
                <MapPin className="mx-1 inline h-3 w-3" />
                to {track.points[track.points.length - 1].latitude.toFixed(4)}, {track.points[track.points.length - 1].longitude.toFixed(4)}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
