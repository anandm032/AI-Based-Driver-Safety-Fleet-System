import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ChevronDown,
  FlaskConical,
  Loader2,
  MapPin,
  Play,
  PlayCircle,
  Plus,
  Search,
  Square,
  X,
} from 'lucide-react';
import { journeyApi, vehicleApi } from '@/lib/apiClient';
import { ScreeningPanel } from '@/pages/ScreeningPanel';
import type { AssignmentHistoryEntry } from '@/types/vehicle';
import type { JourneyEvent, JourneyHistoryEntry, JourneyStatus } from '@/types/journey';
import { useAuth } from '@/context/AuthContext';

const STATUS_BADGE: Record<JourneyStatus, { label: string; cls: string }> = {
  scheduled: { label: 'Scheduled', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  pre_checks: { label: 'Pre-checks', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  in_progress: { label: 'In progress', cls: 'bg-brand-50 text-brand-700 border-brand-200' },
  completed: { label: 'Completed', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  aborted: { label: 'Aborted', cls: 'bg-red-50 text-red-600 border-red-200' },
};

const SCREENING_LABEL: Record<string, { label: string; cls: string }> = {
  pass: { label: 'Screening: pass', cls: 'text-emerald-600' },
  failed: { label: 'Screening: FAILED', cls: 'text-red-600' },
  inconclusive: { label: 'Screening: inconclusive', cls: 'text-amber-600' },
  not_completed: { label: 'Screening: not completed', cls: 'text-slate-400' },
};

const inputCls =
  'mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none';

export function JourneysPage() {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [journeys, setJourneys] = useState<JourneyHistoryEntry[]>([]);
  const [assignments, setAssignments] = useState<AssignmentHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [expandedEvents, setExpandedEvents] = useState<number | null>(null);
  const [events, setEvents] = useState<JourneyEvent[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [assignmentId, setAssignmentId] = useState<number | ''>('');
  const [startLocation, setStartLocation] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Pre-checks screening: which journey has its screening panel open.
  const [screeningFor, setScreeningFor] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [journeyList, assignmentHistory] = await Promise.all([
        journeyApi.history(),
        vehicleApi.assignmentHistory(),
      ]);
      setJourneys(journeyList);
      setAssignments(assignmentHistory.filter((a) => a.assigned_to === null));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load journeys');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const toggleEvents = async (journeyId: number) => {
    if (expandedEvents === journeyId) {
      setExpandedEvents(null);
      return;
    }
    setExpandedEvents(journeyId);
    setEventsLoading(true);
    try {
      setEvents(await journeyApi.events(journeyId));
    } catch {
      setEvents([]);
    } finally {
      setEventsLoading(false);
    }
  };

  const submitJourney = async (e: React.FormEvent) => {
    e.preventDefault();
    if (assignmentId === '') return;
    setFormError(null);
    setSubmitting(true);
    try {
      const assignment = assignments.find((a) => a.id === assignmentId);
      await journeyApi.create({
        driver_id: assignment!.driver_id,
        vehicle_id: assignment!.vehicle_id,
        start_location: startLocation,
      });
      setAssignmentId('');
      setStartLocation('');
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Journey creation failed');
    } finally {
      setSubmitting(false);
    }
  };

  const doAction = async (journeyId: number, action: () => Promise<unknown>) => {
    setBusyId(journeyId);
    setActionError(null);
    try {
      await action();
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setBusyId(null);
    }
  };

  const openPreChecks = async (j: JourneyHistoryEntry) => {
    await doAction(j.id, () => journeyApi.startPreChecks(j.id));
    setScreeningFor(j.id);
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return journeys;
    return journeys.filter(
      (j) =>
        j.driver_name?.toLowerCase().includes(q) ||
        j.vehicle_registration?.toLowerCase().includes(q) ||
        String(j.id).includes(q),
    );
  }, [journeys, query]);

  const activeCount = journeys.filter((j) => j.status === 'in_progress').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Journeys</h1>
          <p className="text-sm text-slate-500">
            {activeCount} active · every journey is tied to its driver, vehicle and screening record.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search driver, vehicle, ID"
              className="w-60 rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
            />
          </div>
          {canManage && (
            <button
              onClick={() => setShowForm((v) => !v)}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
            >
              {showForm ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
              {showForm ? 'Cancel' : 'New journey'}
            </button>
          )}
        </div>
      </div>

      {canManage && showForm && (
        <form onSubmit={submitJourney} className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Schedule journey from an active assignment</h2>
          <p className="text-xs text-slate-400">
            Journeys can only be created for driver-vehicle pairs with a current assignment.
          </p>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600">Assignment (driver + vehicle)</label>
              <select required value={assignmentId}
                onChange={(e) => setAssignmentId(e.target.value === '' ? '' : Number(e.target.value))}
                className={inputCls}>
                <option value="">Select assignment…</option>
                {assignments.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.driver_code} {a.driver_name} — {a.vehicle_code} {a.vehicle_registration}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Start location</label>
              <input value={startLocation} placeholder="e.g. Central Depot"
                onChange={(e) => setStartLocation(e.target.value)} className={inputCls} />
            </div>
          </div>
          {assignments.length === 0 && (
            <p className="text-xs text-amber-600">
              No active assignments — assign a driver to a vehicle on the Vehicles page first.
            </p>
          )}
          {formError && (
            <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-600" role="alert">
              {formError}
            </p>
          )}
          <button type="submit" disabled={submitting || assignments.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors">
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlayCircle className="h-4 w-4" />}
            {submitting ? 'Creating…' : 'Schedule journey'}
          </button>
        </form>
      )}

      {actionError && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700" role="alert">
          {actionError}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading journeys…
        </div>
      ) : error ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-700">
          {error} — make sure the backend is running, then retry.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((j) => {
            const badge = STATUS_BADGE[j.status];
            const screening = j.latest_screening_result
              ? SCREENING_LABEL[j.latest_screening_result]
              : null;
            const canPreChecks = canManage && j.status === 'scheduled';
            const canStart =
              canManage &&
              j.status === 'pre_checks' &&
              (j.latest_screening_result === null || j.latest_screening_result === 'pass');
            const canEnd = canManage && j.status === 'in_progress';
            return (
              <div key={j.id} className="rounded-xl border border-slate-200 bg-white p-5">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                  <span className="font-mono text-xs font-semibold text-brand-700">#{j.id}</span>
                  <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${badge.cls}`}>
                    {badge.label}
                  </span>
                  <span className="text-sm font-medium text-slate-900">
                    {j.driver_name} <span className="font-mono text-xs text-slate-400">({j.driver_code})</span>
                  </span>
                  <span className="text-sm text-slate-600">
                    {j.vehicle_code} · {j.vehicle_registration}
                  </span>
                  {screening && (
                    <span className={`text-xs font-medium ${screening.cls}`}>
                      {j.latest_screening_is_simulation && (
                        <span className="mr-1 rounded bg-slate-100 px-1 py-0.5 text-[10px] uppercase text-slate-400">
                          simulated
                        </span>
                      )}
                      {screening.label}
                    </span>
                  )}
                  <div className="ml-auto flex items-center gap-2">
                    {canPreChecks && (
                      <button
                        onClick={() => openPreChecks(j)}
                        disabled={busyId === j.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700 hover:bg-brand-100 disabled:opacity-50 transition-colors"
                      >
                        <FlaskConical className="h-3.5 w-3.5" /> Pre-checks
                      </button>
                    )}
                    {canStart && (
                      <button
                        onClick={() => doAction(j.id, () => journeyApi.start(j.id, j.start_location))}
                        disabled={busyId === j.id}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-50 transition-colors"
                      >
                        {busyId === j.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
                        Start
                      </button>
                    )}
                    {canEnd && (
                      <button
                        onClick={() => doAction(j.id, () => journeyApi.end(j.id, j.end_location || j.start_location, 'completed'))}
                        disabled={busyId === j.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 transition-colors"
                      >
                        <Square className="h-3.5 w-3.5" /> End
                      </button>
                    )}
                    <button
                      onClick={() => toggleEvents(j.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-50 transition-colors"
                    >
                      Events
                      <ChevronDown className={`h-3.5 w-3.5 transition-transform ${expandedEvents === j.id ? 'rotate-180' : ''}`} />
                    </button>
                  </div>
                </div>

                {(j.start_location || j.end_location) && (
                  <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-500">
                    {j.start_location && (
                      <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" /> from {j.start_location}</span>
                    )}
                    {j.end_location && (
                      <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" /> to {j.end_location}</span>
                    )}
                  </div>
                )}

                {/* Screening gate panel during pre-checks */}
                {canManage && j.status === 'pre_checks' && screeningFor === j.id && (
                  <ScreeningPanel journey={j} onComplete={load} onClose={() => setScreeningFor(null)} />
                )}

                {/* Event timeline */}
                {expandedEvents === j.id && (
                  <div className="mt-4 border-t border-slate-100 pt-3">
                    {eventsLoading ? (
                      <p className="text-xs text-slate-400">Loading events…</p>
                    ) : events.length === 0 ? (
                      <p className="text-xs text-slate-400">No events recorded.</p>
                    ) : (
                      <ol className="space-y-1.5">
                        {events.map((ev) => (
                          <li key={ev.id} className="flex items-baseline gap-2 text-xs">
                            <span className="font-mono text-slate-400">
                              {new Date(ev.created_at + 'Z').toLocaleTimeString()}
                            </span>
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 font-medium text-slate-600">
                              {ev.event_type}
                            </span>
                            {ev.detail && <span className="text-slate-500">{ev.detail}</span>}
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                )}
              </div>
            );
          })}
          {filtered.length === 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-400">
              No journeys match your search.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
