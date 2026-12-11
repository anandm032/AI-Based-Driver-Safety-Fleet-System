import { useCallback, useEffect, useState } from 'react';
import { UserPlus, Loader2, Phone, Search, X } from 'lucide-react';
import { driverApi } from '@/lib/apiClient';
import type { Driver, DriverCreateInput } from '@/types/driver';
import { useAuth } from '@/context/AuthContext';

const EMPTY_FORM: DriverCreateInput = {
  full_name: '',
  license_number: '',
  license_expiry: '',
  phone: '',
};

const STATUS_BADGE: Record<Driver['status'], string> = {
  active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  inactive: 'bg-slate-100 text-slate-500 border-slate-200',
  suspended: 'bg-red-50 text-red-600 border-red-200',
};

export function DriversPage() {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'fleet_manager';

  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<DriverCreateInput>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setDrivers(await driverApi.list());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load drivers');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await driverApi.create(form);
      setForm(EMPTY_FORM);
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Registration failed');
    } finally {
      setSubmitting(false);
    }
  };

  const deactivate = async (driver: Driver) => {
    await driverApi.deactivate(driver.id);
    await load();
  };

  const filtered = drivers.filter((d) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      d.full_name.toLowerCase().includes(q) ||
      d.driver_code.toLowerCase().includes(q) ||
      d.license_number.toLowerCase().includes(q)
    );
  });

  const inputCls =
    'mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Drivers</h1>
          <p className="text-sm text-slate-500">Registered drivers with unique Driver IDs and licence records.</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search name, ID or licence"
              className="w-56 rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
            />
          </div>
          {canManage && (
            <button
              onClick={() => setShowForm((v) => !v)}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
            >
              {showForm ? <X className="h-4 w-4" /> : <UserPlus className="h-4 w-4" />}
              {showForm ? 'Cancel' : 'Register driver'}
            </button>
          )}
        </div>
      </div>

      {showForm && canManage && (
        <form onSubmit={submit} className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">New driver registration</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-medium text-slate-600">Full name</label>
              <input required minLength={2} value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })} className={inputCls} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Licence number</label>
              <input required minLength={4} value={form.license_number}
                onChange={(e) => setForm({ ...form, license_number: e.target.value })} className={inputCls} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Licence expiry</label>
              <input required type="date" value={form.license_expiry}
                onChange={(e) => setForm({ ...form, license_expiry: e.target.value })} className={inputCls} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Phone</label>
              <input required minLength={7} value={form.phone} placeholder="+91…"
                onChange={(e) => setForm({ ...form, phone: e.target.value })} className={inputCls} />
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
            {submitting ? 'Registering…' : 'Register driver'}
          </button>
        </form>
      )}

      {loading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading drivers…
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
                <th className="px-5 py-3">Driver ID</th>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3 hidden md:table-cell">Licence</th>
                <th className="px-5 py-3 hidden lg:table-cell">Expiry</th>
                <th className="px-5 py-3 hidden sm:table-cell">Phone</th>
                <th className="px-5 py-3">Status</th>
                {canManage && <th className="px-5 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50 transition-colors">
                  <td className="px-5 py-3 font-mono text-xs font-medium text-brand-700">{d.driver_code}</td>
                  <td className="px-5 py-3 font-medium text-slate-900">{d.full_name}</td>
                  <td className="px-5 py-3 hidden md:table-cell font-mono text-xs text-slate-500">{d.license_number}</td>
                  <td className="px-5 py-3 hidden lg:table-cell text-slate-600">{d.license_expiry}</td>
                  <td className="px-5 py-3 hidden sm:table-cell text-slate-600">
                    <span className="inline-flex items-center gap-1.5"><Phone className="h-3 w-3 text-slate-400" />{d.phone}</span>
                  </td>
                  <td className="px-5 py-3">
                    <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${STATUS_BADGE[d.status]}`}>
                      {d.status}
                    </span>
                  </td>
                  {canManage && (
                    <td className="px-5 py-3 text-right">
                      {d.status !== 'inactive' && (
                        <button
                          onClick={() => deactivate(d)}
                          className="text-xs font-medium text-red-600 hover:text-red-700"
                        >
                          Deactivate
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-sm text-slate-400">
                    No drivers match your search.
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
