import { useState, type FormEvent } from 'react';
import { Car, LogIn, Search, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { DriverTerminalPage } from '@/pages/DriverTerminalPage';
import { PublicVerifyPage } from '@/pages/PublicVerifyPage';

type EntryMode = 'driver_terminal' | 'verify_driver' | 'owner_login';

export function LoginPage() {
  const { login } = useAuth();
  const [mode, setMode] = useState<EntryMode>('driver_terminal');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(username, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 p-4 md:p-8">
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-blue-600 flex items-center justify-center">
              <ShieldCheck className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900">Driver Safety & Fleet Management</h1>
              <p className="text-xs text-slate-500">Select In-Vehicle Terminal, Employer Lookup, or Owner Portal</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setMode('driver_terminal')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                mode === 'driver_terminal'
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <Car className="h-4 w-4" /> Driver Cabin Terminal
            </button>
            <button
              onClick={() => setMode('verify_driver')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                mode === 'verify_driver'
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <Search className="h-4 w-4" /> Verify Driver ID (Hiring)
            </button>
            <button
              onClick={() => setMode('owner_login')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                mode === 'owner_login'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <LogIn className="h-4 w-4" /> Fleet Owner / Admin
            </button>
          </div>
        </div>

        {mode === 'driver_terminal' && <DriverTerminalPage />}

        {mode === 'verify_driver' && <PublicVerifyPage />}

        {mode === 'owner_login' && (
          <div className="mx-auto max-w-md">
            <form onSubmit={submit} className="rounded-xl border border-slate-200 bg-white p-6 space-y-4 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">Fleet Owner / Admin Sign In</h2>
              <div>
                <label htmlFor="username" className="block text-sm font-medium text-slate-700">Username</label>
                <input
                  id="username"
                  type="text"
                  autoComplete="username"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none"
                  placeholder="e.g. admin"
                />
              </div>
              <div>
                <label htmlFor="password" className="block text-sm font-medium text-slate-700">Password</label>
                <input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none"
                  placeholder="Your password"
                />
              </div>

              {error && (
                <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-600" role="alert">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
              >
                <LogIn className="h-4 w-4" />
                {busy ? 'Signing in?' : 'Sign in to Owner Dashboard'}
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}
