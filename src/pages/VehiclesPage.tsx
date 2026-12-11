import { useCallback, useEffect, useState } from 'react';
import {
  CalendarClock,
  History,
  Loader2,
  Plus,
  Search,
  Truck,
  Unplug,
  UserCheck,
  Wrench,
  X,
} from 'lucide-react';
import { driverApi, vehicleApi } from '@/lib/apiClient';
import type { Driver } from '@/types/driver';
import type { AssignmentHistoryEntry, Vehicle, VehicleCreateInput, VehicleStatus } from '@/types/vehicle';
import { useAuth } from '@/context/AuthContext';

const EMPTY_VEHICLE: VehicleCreateInput = {
  registration_number: '',
  make: '',
  model: '',
  model_year: new Date().getFullYear(),
};

const VEHICLE_STATUS_BADGE: Record<VehicleStatus, { label: string; cls: string }> = {
  available: { label: 'Available', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  in_use: { label: 'In use', cls: 'bg-brand-50 text-brand-700 border-brand-200' },
  maintenance: { label: 'Maintenance', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
};

const inputCls =
  'mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none disabled:bg-slate-50 disabled:text-slate-400';

export function VehiclesPage() {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [history, setHistory] = useState<AssignmentHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<VehicleCreateInput>(EMPTY_VEHICLE);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Assignment form state (which vehicle gets which driver, from when)
  const [assignVehicleId, setAssignVehicleId] = useState<number | ''>('');
  const [assignDriverId, setAssignDriverId] = useState<number | ''>('');
  const [assignFrom, setAssignFrom] = useState(() => new Date().toISOString().slice(0, 10));
  const [assignError, setAssignError] = useState<string | null>(null);
  const [assigning, setAssigning] = useState(false);

  const [endingId, setEndingId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [vehicleList, historyList] = await Promise.all([
        vehicleApi.list(),
        vehicleApi.assignmentHistory(),
      ]);
      setVehicles(vehicleList);
      setHistory(historyList);
      try {
        setDrivers(await driverApi.list());
      } catch {
        // Driver list failing alone shouldn't block the page; assignment form shows a hint.
        setDrivers([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load vehicles');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const activeAssignmentByVehicle = new Map<number, AssignmentHistoryEntry>();
  for (const entry of history) {
    if (entry.assigned_to === null && !activeAssignmentByVehicle.has(entry.vehicle_id)) {
      activeAssignmentByVehicle.set(entry.vehicle_id, entry);
    }
  }

  const submitVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await vehicleApi.create(form);
      setForm(EMPTY_VEHICLE);
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Registration failed');
    } finally {
      setSubmitting(false);
    }
  };

  const submitAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (assignVehicleId === '' || assignDriverId === '') return;
    setAssignError(null);
    setAssigning(true);
    try {
      await vehicleApi.assignDriver({
        driver_id: Number(assignDriverId),
        vehicle_id: Number(assignVehicleId),
        assigned_from: assignFrom,
      });
      setAssignDriverId('');
      await load();
    } catch (err) {
      setAssignError(err instanceof Error ? err.message : 'Assignment failed');
    } finally {
      setAssigning(false);
    }
  };

  const endAssignment = async (entry: AssignmentHistoryEntry) => {
    setEndingId(entry.id);
    setAssignError(null);
    try {
      await vehicleApi.endAssignment(entry.id, new Date().toISOString().slice(0, 10));
      await load();
    } catch (err) {
      setAssignError(err instanceof Error ? err.message : 'Could not end assignment');
    } finally {
      setEndingId(null);
    }
  };

  const filtered = vehicles.filter((v) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      v.vehicle_code.toLowerCase().includes(q) ||
      v.registration_number.toLowerCase().includes(q) ||
      `${v.make} ${v.model}`.toLowerCase().includes(q)
    );
  });

  const activeDrivers = drivers.filter((d) => d.status === 'active');
  const unassignedVehicles = vehicles.filter((v) => v.status === 'available');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Vehicles</h1>
          <p className="text-sm text-slate-500">Fleet records, driver assignments and assignment history.</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search code, registration, model"
              className="w-60 rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
            />
          </div>
          {canManage && (
            <button
              onClick={() => setShowForm((v) => !v)}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
            >
              {showForm ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
              {showForm ? 'Cancel' : 'Register vehicle'}
            </button>
          )}
        </div>
      </div>

      {canManage && (
        <div className="grid gap-4 lg:grid-cols-2">
          {showForm && (
            <form onSubmit={submitVehicle} className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
              <h2 className="text-sm font-semibold text-slate-900">New vehicle registration</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-slate-600">Registration number</label>
                  <input required minLength={4} value={form.registration_number}
                    placeholder="e.g. TS09EF1234"
                    onChange={(e) => setForm({ ...form, registration_number: e.target.value.toUpperCase() })}
                    className={inputCls} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600">Model year</label>
                  <input required type="number" min={1980} max={2100} value={form.model_year}
                    onChange={(e) => setForm({ ...form, model_year: Number(e.target.value) })}
                    className={inputCls} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600">Make</label>
                  <input required minLength={2} value={form.make}
                    onChange={(e) => setForm({ ...form, make: e.target.value })} className={inputCls} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600">Model</label>
                  <input required minLength={1} value={form.model}
                    onChange={(e) => setForm({ ...form, model: e.target.value })} className={inputCls} />
                </div>
              </div>
              {formError && (
                <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-600" role="alert">
                  {formError}
                </p>
              )}
              <button type="submit" disabled={submitting}
                className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors">
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {submitting ? 'Registering…' : 'Register vehicle'}
              </button>
            </form>
          )}

          <form onSubmit={submitAssignment} className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">Assign driver to vehicle</h2>
            <p className="text-xs text-slate-400">A vehicle can have only one active driver at a time.</p>
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-600">Driver</label>
                <select required value={assignDriverId} onChange={(e) => setAssignDriverId(e.target.value === '' ? '' : Number(e.target.value))} className={inputCls}>
                  <option value="">Select driver…</option>
                  {activeDrivers.map((d) => (
                    <option key={d.id} value={d.id}>{d.driver_code} — {d.full_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Vehicle (available)</label>
                <select required value={assignVehicleId} onChange={(e) => setAssignVehicleId(e.target.value === '' ? '' : Number(e.target.value))} className={inputCls}>
                  <option value="">Select vehicle…</option>
                  {unassignedVehicles.map((v) => (
                    <option key={v.id} value={v.id}>{v.vehicle_code} — {v.registration_number}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">From (date)</label>
                <input required type="date" value={assignFrom}
                  onChange={(e) => setAssignFrom(e.target.value)} className={inputCls} />
              </div>
            </div>
            {drivers.length === 0 && (
              <p className="text-xs text-amber-600">No drivers loaded — register drivers first (Drivers page).</p>
            )}
            {assignError && (
              <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-600" role="alert">
                {assignError}
              </p>
            )}
            <button type="submit" disabled={assigning || drivers.length === 0 || unassignedVehicles.length === 0}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60 transition-colors">
              {assigning ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserCheck className="h-4 w-4" />}
              {assigning ? 'Assigning…' : 'Assign driver'}
            </button>
          </form>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading vehicles…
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
                <th className="px-5 py-3">Vehicle ID</th>
                <th className="px-5 py-3">Registration</th>
                <th className="px-5 py-3 hidden md:table-cell">Make / Model</th>
                <th className="px-5 py-3 hidden lg:table-cell">Year</th>
                <th className="px-5 py-3">Assigned driver</th>
                <th className="px-5 py-3">Status</th>
                {canManage && <th className="px-5 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((v) => {
                const active = activeAssignmentByVehicle.get(v.id);
                const badge = VEHICLE_STATUS_BADGE[v.status];
                return (
                  <tr key={v.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3 font-mono text-xs font-medium text-brand-700">{v.vehicle_code}</td>
                    <td className="px-5 py-3 font-mono text-sm font-medium text-slate-900">{v.registration_number}</td>
                    <td className="px-5 py-3 hidden md:table-cell text-slate-600">{v.make} {v.model}</td>
                    <td className="px-5 py-3 hidden lg:table-cell text-slate-600">{v.model_year}</td>
                    <td className="px-5 py-3 text-slate-600">
                      {active ? (
                        <span className="text-slate-900 font-medium">
                          {active.driver_name} <span className="font-mono text-xs text-slate-400">({active.driver_code})</span>
                        </span>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      <span className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium ${badge.cls}`}>
                        {v.status === 'maintenance' && <Wrench className="h-3 w-3" />}
                        {badge.label}
                      </span>
                    </td>
                    {canManage && (
                      <td className="px-5 py-3 text-right">
                        {active && (
                          <button
                            onClick={() => endAssignment(active)}
                            disabled={endingId === active.id}
                            className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700 disabled:opacity-50"
                          >
                            {endingId === active.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Unplug className="h-3 w-3" />}
                            End assignment
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-sm text-slate-400">
                    No vehicles match your search.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <History className="h-4 w-4 text-slate-400" /> Assignment history
          <span className="ml-auto text-xs font-normal text-slate-400">{history.length} records</span>
        </h2>
        {history.length === 0 ? (
          <p className="mt-3 text-sm text-slate-400">No assignments recorded yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100">
            {history.map((h) => (
              <li key={h.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2.5 text-sm">
                <span className="font-mono text-xs text-brand-700">{h.vehicle_code}</span>
                <span className="text-slate-900 font-medium">{h.driver_name ?? h.driver_id}</span>
                <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                  <CalendarClock className="h-3 w-3" />
                  {h.assigned_from} → {h.assigned_to ?? 'active'}
                </span>
                {h.assigned_to === null && (
                  <span className="rounded-full bg-brand-50 border border-brand-200 px-2 py-0.5 text-[11px] font-medium text-brand-700">
                    Active now
                  </span>
                )}
                {h.notes && <span className="text-xs text-slate-400 italic truncate">{h.notes}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
