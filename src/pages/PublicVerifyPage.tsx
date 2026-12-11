import { useState, type FormEvent } from 'react';
import { Award, FileWarning, Navigation, Search, ShieldCheck } from 'lucide-react';
import { apiRequest } from '@/lib/apiClient';

interface VerifiedDriverProfile {
  driver_id: number;
  driver_code: string;
  full_name: string;
  license_number: string;
  license_expiry: string;
  status: string;
  current_score: number;
  total_km: number;
  critical_flags: number;
  score_breakdown: Record<string, number>;
  past_12_months_violations_count: number;
  past_12_months_violations: Array<{
    id: number;
    violation_type: string;
    severity: string;
    verification_status: string;
    occurred_at: string;
  }>;
  total_archived_violations: number;
}

export function PublicVerifyPage() {
  const [query, setQuery] = useState('DRV-0002');
  const [profile, setProfile] = useState<VerifiedDriverProfile | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setProfile(null);
    try {
      const data = await apiRequest<VerifiedDriverProfile>(
        `/terminal/verify-driver?query=${encodeURIComponent(trimmed)}`,
        { auth: false },
      );
      setProfile(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Driver not found');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="h-5 w-5 text-blue-600" />
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Cross-Company Driver Safety & Hiring Verification
            </h2>
            <p className="text-sm text-slate-500">
              Enter a Commercial Driver ID (e.g. DRV-0002) or Driving License Number (e.g. KL07-2026-8841) to inspect portable safety records.
            </p>
          </div>
        </div>

        <form onSubmit={handleSearch} className="flex flex-wrap gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Commercial Driver ID or License Number?"
            className="min-w-64 flex-1 rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Search className="h-4 w-4" />
            {loading ? 'Searching?' : 'Verify Driver'}
          </button>
        </form>

        {error && (
          <p className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </p>
        )}
      </div>

      {profile && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <span className="rounded bg-blue-50 px-2.5 py-1 font-mono text-xs font-semibold text-blue-700">
                {profile.driver_code}
              </span>
              <h3 className="mt-2 text-xl font-bold text-slate-900">{profile.full_name}</h3>
              <p className="text-sm text-slate-500">
                License: <span className="font-mono text-slate-700">{profile.license_number}</span> ? Expires {profile.license_expiry}
              </p>
            </div>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold uppercase text-emerald-700">
              {profile.status}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                <Award className="h-4 w-4 text-blue-600" />
                <span>Current Safety Score</span>
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {profile.current_score} <span className="text-base font-normal text-slate-500">/ 100</span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                <Navigation className="h-4 w-4 text-emerald-600" />
                <span>Total Distance Covered</span>
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {profile.total_km} <span className="text-base font-normal text-slate-500">km</span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                <FileWarning className="h-4 w-4 text-amber-600" />
                <span>Past 12-Month Violations</span>
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {profile.past_12_months_violations_count}{' '}
                <span className="text-xs font-normal text-slate-500">
                  ({profile.total_archived_violations} total archived)
                </span>
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <h4 className="text-sm font-semibold text-slate-800">Past 12-Month Violation History</h4>
            {profile.past_12_months_violations.length === 0 ? (
              <p className="text-sm text-slate-500">Clean record ? no violations in the past 12 months.</p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {profile.past_12_months_violations.map((v) => (
                  <div key={v.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm">
                    <span className="font-medium text-slate-800">{v.violation_type}</span>
                    <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                      {v.severity}
                    </span>
                    <span className="text-xs text-slate-500">{new Date(v.occurred_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
