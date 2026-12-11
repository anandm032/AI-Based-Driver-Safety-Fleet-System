import { useCallback, useEffect, useState } from 'react';
import { FlaskConical, Loader2, Play, ShieldAlert, X } from 'lucide-react';
import { screeningApi, sensorApi } from '@/lib/apiClient';
import type { ScreeningConfigInfo } from '@/lib/apiClient';
import type { JourneyHistoryEntry } from '@/types/journey';
import { useAuth } from '@/context/AuthContext';

export function ScreeningPanel({
  journey,
  onComplete,
  onClose,
}: {
  journey: JourneyHistoryEntry;
  onComplete: () => void;
  onClose: () => void;
}) {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [config, setConfig] = useState<ScreeningConfigInfo | null>(null);
  const [screeningId, setScreeningId] = useState<number | null>(null);
  const [outcome, setOutcome] = useState<{ result: string; raw: number | null; notes: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    sensorApi
      .listScreeningConfig()
      .then(setConfig)
      .catch(() => setConfig(null));
  }, []);

  const runDeviceEvaluation = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      let id = screeningId;
      if (!id) {
        const created = await screeningApi.create({
          driver_id: journey.driver_id,
          journey_id: journey.id,
          is_simulation: true,
        });
        id = created.id;
        setScreeningId(id);
      }
      const evaluated = await sensorApi.evaluateScreening(id);
      setOutcome({
        result: evaluated.result,
        raw: evaluated.raw_reading,
        notes: evaluated.notes,
      });
      onComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Device evaluation failed');
    } finally {
      setBusy(false);
    }
  }, [screeningId, journey, onComplete]);

  const resultColour =
    outcome?.result === 'pass'
      ? 'text-emerald-600'
      : outcome?.result === 'failed'
        ? 'text-red-600'
        : 'text-amber-600';

  return (
    <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
      <p className="flex items-center gap-2 text-sm font-medium text-amber-800">
        <ShieldAlert className="h-4 w-4" /> Pre-journey alcohol screening
      </p>
      <p className="mt-1 text-xs leading-relaxed text-amber-700">
        The MQ-3 is a prototype alcohol-<strong>vapour</strong> sensor. Results are screening statuses
        only — never blood-alcohol or legal measurements. Evaluation collects real protocol samples
        from the simulated device and applies the configured threshold.
      </p>

      {config && (
        <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 rounded-lg bg-white/70 p-3 text-xs text-slate-600 sm:grid-cols-4">
          <span>
            Baseline: <strong>{config.baseline_raw}</strong>
          </span>
          <span>
            Threshold: <strong>+{config.threshold_delta}</strong>
          </span>
          <span>
            Min samples: <strong>{config.min_samples}</strong>
          </span>
          <span>
            Stability limit: <strong>±{config.max_sample_spread}</strong>
          </span>
        </div>
      )}

      {canManage && !outcome && (
        <button
          onClick={runDeviceEvaluation}
          disabled={busy}
          className="mt-3 inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors"
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {busy ? 'Collecting samples…' : 'Run device evaluation'}
        </button>
      )}

      {outcome && (
        <div className="mt-3 rounded-lg bg-white p-3">
          <p className={`text-sm font-semibold ${resultColour}`}>
            Result: {outcome.result}
            {outcome.raw !== null && ` (median raw ${outcome.raw})`}
          </p>
          {outcome.notes && <p className="mt-1 text-xs text-slate-500">{outcome.notes}</p>}
        </div>
      )}

      {error && (
        <p className="mt-2 rounded bg-red-50 border border-red-200 px-2 py-1 text-xs text-red-600" role="alert">
          {error}
        </p>
      )}

      <button onClick={onClose} className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-700">
        <X className="h-3 w-3" /> Close panel
      </button>
    </div>
  );
}
