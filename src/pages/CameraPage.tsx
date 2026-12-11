import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  ChevronDown,
  HelpCircle,
  Loader2,
  Play,
  RefreshCw,
  ShieldAlert,
  X,
} from 'lucide-react';
import { journeyApi, sensorApi, violationApi } from '@/lib/apiClient';
import type { JourneyHistoryEntry } from '@/types/journey';
import type { Violation } from '@/types/violation';
import type { CameraConfigInfo, CameraRunResult, DetectionOutcome } from '@/types/camera';
import { CAMERA_TYPE_LABEL } from '@/types/camera';
import { useAuth } from '@/context/AuthContext';

const inputCls =
  'block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none';

const SEVERITY_BADGE: Record<string, string> = {
  minor: 'bg-slate-100 text-slate-600 border-slate-200',
  major: 'bg-amber-50 text-amber-700 border-amber-200',
  critical: 'bg-red-50 text-red-600 border-red-200',
};

const VERIFICATION_BADGE: Record<string, { label: string; cls: string }> = {
  pending: { label: 'Awaiting review', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  verified: { label: 'Verified', cls: 'bg-red-50 text-red-600 border-red-200' },
  rejected: { label: 'Rejected', cls: 'bg-slate-100 text-slate-500 border-slate-200' },
  uncertain: { label: 'Uncertain', cls: 'bg-slate-100 text-slate-500 border-slate-200' },
};

function OutcomeRow({ outcome }: { outcome: DetectionOutcome }) {
  const uncertain = outcome.verification_status === 'uncertain';
  return (
    <li className={`flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border px-3 py-2 text-sm ${uncertain ? 'border-slate-200 bg-slate-50' : 'border-amber-200 bg-amber-50'}`}>
      <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${uncertain ? 'border-slate-200 text-slate-500' : 'border-amber-300 text-amber-700'}`}>
        {uncertain ? <HelpCircle className="h-3 w-3" /> : <ShieldAlert className="h-3 w-3" />}
        {CAMERA_TYPE_LABEL[outcome.violation_type] ?? outcome.violation_type}
      </span>
      <span className="font-mono text-xs text-slate-500">conf {outcome.confidence.toFixed(2)}</span>
      <span className="font-mono text-xs text-slate-400">{outcome.frame_id}</span>
      <span className="ml-auto text-xs font-medium text-slate-600">
        {uncertain
          ? 'below threshold — logged, raises nothing on its own'
          : 'violation recorded, awaiting review'}
      </span>
    </li>
  );
}

export function CameraPage() {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [journeys, setJourneys] = useState<JourneyHistoryEntry[]>([]);
  const [selectedId, setSelectedId] = useState<number | ''>('');
  const [config, setConfig] = useState<CameraConfigInfo | null>(null);
  const [lastRun, setLastRun] = useState<CameraRunResult | null>(null);
  const [violations, setViolations] = useState<Violation[]>([]);
  const [expandedVerify, setExpandedVerify] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [history, cameraConfig] = await Promise.all([
        journeyApi.history(),
        sensorApi.cameraConfig().catch(() => null),
      ]);
      setJourneys(history);
      setConfig(cameraConfig);
      setSelectedId((current) => {
        if (current !== '' && history.some((j) => j.id === current)) return current;
        const preferred = history.find((j) => j.status === 'in_progress') ?? history[0];
        return preferred ? preferred.id : '';
      });
      setViolations(await violationApi.list());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load camera data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runSimulatedFrame = async () => {
    if (selectedId === '') return;
    setBusy(true);
    setActionError(null);
    try {
      // SimulatedCamera-style detection: confidence straddles the threshold
      // so both the pending and uncertain paths are visible in demos.
      const types = ['phone_usage', 'drowsiness', 'distraction', 'smoking', 'seatbelt'];
      const type = types[Math.floor(Math.random() * types.length)];
      const confident = Math.random() >= 0.35;
      const confidence = confident
        ? Math.round((0.78 + Math.random() * 0.19) * 100) / 100
        : Math.round((0.3 + Math.random() * 0.4) * 100) / 100;
      const result = await sensorApi.processCameraRun({
        journey_id: selectedId,
        detections: [
          {
            violation_type: type,
            confidence,
            frame_id: `sim-frame-${Date.now()}`,
          },
        ],
        device_id: 'simulated-camera',
        is_simulation: true,
      });
      setLastRun(result);
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Camera run failed');
    } finally {
      setBusy(false);
    }
  };

  const verify = async (v: Violation, status: 'verified' | 'rejected') => {
    setBusy(true);
    setActionError(null);
    try {
      await violationApi.verify(v.id, { verification_status: status });
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Update failed');
    } finally {
      setBusy(false);
    }
  };

  const selected = journeys.find((j) => j.id === selectedId);
  const canRun = canManage && selected?.status === 'in_progress';

  const cameraViolations = useMemo(
    () => violations.filter((v) => v.source === 'camera'),
    [violations],
  );
  const pendingCount = cameraViolations.filter((v) => v.verification_status === 'pending').length;

  if (loading) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading camera module…
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">AI Camera</h1>
          <p className="text-sm text-slate-500">
            In-cabin detection pipeline — every result is a model output with confidence, never a
            confirmed fact. Low-confidence detections are logged as uncertain and raise nothing on
            their own.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => { setSelectedId(e.target.value === '' ? '' : Number(e.target.value)); setLastRun(null); }}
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
            onClick={load}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700" role="alert">
          {error} — make sure the backend is running, then retry.
        </div>
      )}
      {actionError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600" role="alert">
          {actionError}
        </div>
      )}

      {config && (
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-sm font-medium text-slate-900">Detection thresholds</p>
          <div className="mt-2 grid grid-cols-2 gap-4 text-xs text-slate-600 sm:grid-cols-3">
            <span>
              Confidence gate: <strong>{config.confidence_threshold}</strong>
              <span className="ml-1 text-slate-400">(at/above → pending violation)</span>
            </span>
            <span>
              Temporal window: <strong>{config.temporal_window}</strong>
              <span className="ml-1 text-slate-400">(frames, Phase 10)</span>
            </span>
            <span className="text-slate-400">{config.note}</span>
          </div>
        </div>
      )}

      {canManage && (
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-sm font-medium text-slate-900">Simulate a camera frame</p>
          <p className="mt-1 text-xs text-slate-500">
            Processes one simulated frame against the selected journey with a random in-cabin
            behaviour and a confidence that sometimes falls below the gate — so you can see both
            the violation and the uncertain paths. Real YOLO inference runs only on the local AI
            runtime once weights are trained.
          </p>
          <button
            onClick={runSimulatedFrame}
            disabled={!canRun || busy}
            className="mt-3 inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Process simulated frame
          </button>
          {!canRun && selectedId !== '' && (
            <span className="ml-3 text-xs text-amber-600">
              Camera runs need a journey that is in progress.
            </span>
          )}
          {lastRun && (
            <div className="mt-4">
              <p className="text-xs font-medium text-slate-600">
                Last run: {lastRun.detections_received} detection(s), {lastRun.violations_created}{' '}
                violation(s) created, {lastRun.uncertain_count} uncertain (gate{' '}
                {lastRun.threshold_used})
              </p>
              <ul className="mt-2 space-y-2">
                {lastRun.outcomes.map((o, i) => <OutcomeRow key={i} outcome={o} />)}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-3">
          <Camera className="h-4 w-4 text-brand-600" />
          <p className="text-sm font-semibold text-slate-900">Camera detections</p>
          <span className="text-xs text-slate-400">{cameraViolations.length} total · {pendingCount} awaiting review</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-2 font-medium">When</th>
                <th className="px-4 py-2 font-medium">Type</th>
                <th className="px-4 py-2 font-medium">Severity</th>
                <th className="px-4 py-2 font-medium">Confidence</th>
                <th className="px-4 py-2 font-medium">Status</th>
                {canManage && <th className="px-4 py-2 font-medium">Review</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {cameraViolations.length === 0 ? (
                <tr>
                  <td colSpan={canManage ? 6 : 5} className="px-4 py-8 text-center text-sm text-slate-400">
                    No camera detections recorded yet.
                  </td>
                </tr>
              ) : (
                cameraViolations.map((v) => {
                  const badge = VERIFICATION_BADGE[v.verification_status] ?? VERIFICATION_BADGE.pending;
                  return (
                    <tr key={v.id}>
                      <td className="px-4 py-2 font-mono text-xs text-slate-500">
                        {new Date(v.occurred_at + 'Z').toLocaleString()}
                      </td>
                      <td className="px-4 py-2 text-sm font-medium text-slate-900">
                        {CAMERA_TYPE_LABEL[v.violation_type] ?? v.violation_type}
                        <span className="ml-2 rounded bg-slate-100 px-1 py-0.5 text-[10px] uppercase text-slate-400">
                          simulated
                        </span>
                      </td>
                      <td className="px-4 py-2">
                        <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${SEVERITY_BADGE[v.severity]}`}>
                          {v.severity}
                        </span>
                      </td>
                      <td className="px-4 py-2 font-mono text-xs text-slate-600">{v.confidence.toFixed(2)}</td>
                      <td className="px-4 py-2">
                        <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${badge.cls}`}>
                          {v.verification_status === 'verified' ? <CheckCircle2 className="h-3 w-3" /> : null}
                          {badge.label}
                        </span>
                      </td>
                      {canManage && (
                        <td className="px-4 py-2">
                          {v.verification_status === 'pending' ? (
                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => verify(v, 'verified')}
                                disabled={busy}
                                className="rounded border border-red-200 bg-red-50 px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-100 disabled:opacity-50 transition-colors"
                              >
                                Confirm
                              </button>
                              <button
                                onClick={() => verify(v, 'rejected')}
                                disabled={busy}
                                className="rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50 transition-colors"
                              >
                                Reject
                              </button>
                            </div>
                          ) : (
                            <span className="text-xs text-slate-400">—</span>
                          )}
                        </td>
                      )}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
