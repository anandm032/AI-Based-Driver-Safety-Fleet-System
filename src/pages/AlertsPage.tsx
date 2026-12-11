import { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Clock, Search } from 'lucide-react';
import { alertApi, driverApi, journeyApi, type OwnerAlertItem } from '@/lib/apiClient';

type DriverLookupProfile = Awaited<ReturnType<typeof driverApi.lookup>>;

export function AlertsPage() {
  const [alerts, setAlerts] = useState<OwnerAlertItem[]>([]);
  const [unackOnly, setUnackOnly] = useState(false);
  const [loadingAlerts, setLoadingAlerts] = useState(true);
  const [checkingTimer, setCheckingTimer] = useState(false);
  const [timerStatus, setTimerStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [lookupQuery, setLookupQuery] = useState('');
  const [lookupMode, setLookupMode] = useState<'license_number' | 'driver_code'>('license_number');
  const [profile, setProfile] = useState<DriverLookupProfile | null>(null);
  const [lookupError, setLookupError] = useState<string | null>(null);

  const loadAlerts = async (onlyUnack = unackOnly) => {
    setLoadingAlerts(true);
    setError(null);
    try {
      const rows = await alertApi.list(onlyUnack);
      setAlerts(rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load alerts');
    } finally {
      setLoadingAlerts(false);
    }
  };

  useEffect(() => {
    loadAlerts(unackOnly);
  }, [unackOnly]);

  const handleAck = async (id: number) => {
    try {
      await alertApi.acknowledge(id);
      await loadAlerts(unackOnly);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to acknowledge alert');
    }
  };

  const handlePeriodicCheck = async () => {
    setCheckingTimer(true);
    setTimerStatus(null);
    try {
      const res = await journeyApi.checkPeriodicAlcohol();
      setTimerStatus(`2-hour alcohol timer sweep complete: ${res.alerts_created} alert(s) generated.`);
      await loadAlerts(unackOnly);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to check 2-hour alcohol timers');
    } finally {
      setCheckingTimer(false);
    }
  };

  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    setLookupError(null);
    setProfile(null);
    const trimmed = lookupQuery.trim();
    if (!trimmed) return;
    try {
      const data =
        lookupMode === 'license_number'
          ? await driverApi.lookup({ license_number: trimmed })
          : await driverApi.lookup({ driver_code: trimmed });
      setProfile(data);
    } catch (err) {
      setLookupError(err instanceof Error ? err.message : 'Driver not found');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Owner Alerts & Portable Driver Lookup</h1>
          <p className="text-sm text-slate-500">
            Pre-trip alcohol bypasses, 2-hour mid-journey check alerts, violation alerts, and license score history.
          </p>
        </div>
        <button
          onClick={handlePeriodicCheck}
          disabled={checkingTimer}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <Clock className="h-4 w-4" />
          {checkingTimer ? 'Checking 2h Timers?' : 'Run 2h Alcohol Check'}
        </button>
      </div>

      {timerStatus && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {timerStatus}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Portable Driver Profile Lookup */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex items-center gap-2 font-medium text-slate-900">
          <Search className="h-4 w-4 text-slate-500" />
          <span>Portable Driver Profile Lookup (Hiring & Audits)</span>
        </div>

        <form onSubmit={handleLookup} className="flex flex-wrap gap-2">
          <select
            value={lookupMode}
            onChange={(e) => setLookupMode(e.target.value as 'license_number' | 'driver_code')}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            <option value="license_number">Driving License No.</option>
            <option value="driver_code">Driver ID (DRV-0001)</option>
          </select>
          <input
            type="text"
            value={lookupQuery}
            onChange={(e) => setLookupQuery(e.target.value)}
            placeholder={lookupMode === 'license_number' ? 'Enter license number?' : 'e.g. DRV-0001'}
            className="min-w-60 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Lookup Driver
          </button>
        </form>

        {lookupError && <p className="text-sm text-red-600">{lookupError}</p>}

        {profile && (
          <div className="grid grid-cols-1 gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 sm:grid-cols-4">
            <div>
              <div className="text-xs text-slate-500">Driver</div>
              <div className="font-semibold text-slate-900">
                {profile.full_name} ({profile.driver_code})
              </div>
              <div className="text-xs text-slate-500">License: {profile.license_number}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Safety Score (Base 100)</div>
              <div className="text-lg font-bold text-slate-900">{profile.current_score} / 100</div>
              <div className="text-xs text-slate-500">Critical flags: {profile.critical_flags}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Cumulative Distance</div>
              <div className="text-lg font-bold text-slate-900">{profile.total_km} km</div>
              <div className="text-xs text-slate-500">Status: {profile.status}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Violations (12m / Total Archive)</div>
              <div className="text-lg font-bold text-slate-900">
                {profile.past_12_months_violations_count} / {profile.total_archived_violations}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Owner Alerts Feed */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-medium text-slate-900">
            <Bell className="h-4 w-4 text-amber-600" />
            <span>Vehicle Owner Alerts</span>
          </div>
          <label className="inline-flex items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={unackOnly}
              onChange={(e) => setUnackOnly(e.target.checked)}
              className="rounded border-slate-300"
            />
            Unacknowledged only
          </label>
        </div>

        {loadingAlerts ? (
          <p className="text-sm text-slate-500">Loading alerts?</p>
        ) : alerts.length === 0 ? (
          <p className="text-sm text-slate-500">No owner alerts found.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {alerts.map((alert) => (
              <div key={alert.id} className="flex items-start justify-between gap-4 py-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
                      {alert.alert_type}
                    </span>
                    <span className="text-xs text-slate-400">
                      Driver #{alert.driver_id} ? Vehicle #{alert.vehicle_id}
                      {alert.journey_id ? ` ? Journey #${alert.journey_id}` : ''}
                    </span>
                  </div>
                  <p className="text-sm text-slate-800">{alert.message}</p>
                </div>
                {alert.acknowledged ? (
                  <span className="inline-flex items-center gap-1 text-xs text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" /> Acknowledged
                  </span>
                ) : (
                  <button
                    onClick={() => handleAck(alert.id)}
                    className="shrink-0 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
