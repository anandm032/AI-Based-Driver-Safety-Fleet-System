import { useCallback, useEffect, useState } from 'react';
import { Activity, Cpu, Loader2, Radio, RefreshCw, Satellite, Speaker, Thermometer } from 'lucide-react';
import { sensorApi } from '@/lib/apiClient';
import type { SensorEvent } from '@/types/sensor';

const SENSOR_ICON: Record<SensorEvent['sensor_type'], typeof Cpu> = {
  mq3: Thermometer,
  gps: Satellite,
  camera: Activity,
  buzzer: Speaker,
};

const EVENT_BADGE: Record<SensorEvent['event_type'], { cls: string; label: string }> = {
  connected: { cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', label: 'Connected' },
  disconnected: { cls: 'bg-slate-100 text-slate-500 border-slate-200', label: 'Disconnected' },
  warmup: { cls: 'bg-amber-50 text-amber-700 border-amber-200', label: 'Warm-up' },
  failure: { cls: 'bg-red-50 text-red-600 border-red-200', label: 'Failure' },
  calibration: { cls: 'bg-brand-50 text-brand-700 border-brand-200', label: 'Calibration' },
};

export function HardwarePage() {
  const [events, setEvents] = useState<SensorEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setEvents(await sensorApi.listSensorEvents(filter ?? undefined));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sensor events');
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Hardware</h1>
          <p className="text-sm text-slate-500">
            ESP32 sensor node health: connections, warm-ups, failures — including simulation runs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={filter ?? ''}
            onChange={(e) => setFilter(e.target.value || null)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 outline-none"
          >
            <option value="">All sensors</option>
            <option value="mq3">MQ-3 alcohol</option>
            <option value="gps">GPS</option>
            <option value="camera">Camera</option>
            <option value="buzzer">Buzzer</option>
          </select>
          <button
            onClick={load}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 transition-colors"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-5">
        <p className="flex items-center gap-2 text-sm text-slate-600">
          <Radio className="h-4 w-4 text-slate-400" />
          The HAL supports <strong className="mx-1">simulation</strong> and <strong className="mx-1">USB serial</strong> transports now;
          Wi-Fi arrives later. Physical hardware is optional — all flows work in simulation and are labelled as such.
        </p>
        <p className="mt-2 text-xs text-slate-400 leading-relaxed">
          Run the device simulator locally with: <code className="rounded bg-slate-100 px-1.5 py-0.5">cd backend && python scripts/simulate_esp32.py --duration 10</code>
          . Firmware source and wiring/calibration instructions live in <code className="rounded bg-slate-100 px-1.5 py-0.5">firmware/README.md</code>.
        </p>
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading sensor events…
        </div>
      ) : error ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-700">
          {error} — make sure the backend is running, then retry.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3">Time</th>
                <th className="px-5 py-3">Device</th>
                <th className="px-5 py-3">Sensor</th>
                <th className="px-5 py-3">Event</th>
                <th className="px-5 py-3 hidden md:table-cell">Detail</th>
                <th className="px-5 py-3">Mode</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((ev) => {
                const Icon = SENSOR_ICON[ev.sensor_type] ?? Cpu;
                const badge = EVENT_BADGE[ev.event_type];
                return (
                  <tr key={ev.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">
                      {new Date(ev.created_at + 'Z').toLocaleString()}
                    </td>
                    <td className="px-5 py-3 font-mono text-xs font-medium text-slate-700">{ev.device_id}</td>
                    <td className="px-5 py-3">
                      <span className="inline-flex items-center gap-1.5 text-slate-700">
                        <Icon className="h-3.5 w-3.5 text-slate-400" /> {ev.sensor_type}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${badge.cls}`}>{badge.label}</span>
                    </td>
                    <td className="px-5 py-3 hidden md:table-cell text-slate-500">{ev.detail || '—'}</td>
                    <td className="px-5 py-3">
                      {ev.is_simulation ? (
                        <span className="rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 text-[11px] font-medium uppercase text-slate-500">
                          Simulated
                        </span>
                      ) : (
                        <span className="rounded-full bg-brand-50 border border-brand-200 px-2 py-0.5 text-[11px] font-medium text-brand-700">
                          Live device
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
              {events.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-sm text-slate-400">
                    No sensor events recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
