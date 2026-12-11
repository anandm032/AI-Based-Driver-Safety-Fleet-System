import { LogOut, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

interface AppHeaderProps {
  status: 'checking' | 'online' | 'offline';
  appName?: string;
  environment?: string;
  version?: string;
}

const STATUS_STYLES: Record<AppHeaderProps['status'], { dot: string; label: string; text: string }> = {
  checking: { dot: 'bg-amber-400', label: 'Connecting…', text: 'text-amber-600' },
  online: { dot: 'bg-emerald-500', label: 'Backend online', text: 'text-emerald-600' },
  offline: { dot: 'bg-red-500', label: 'Backend offline', text: 'text-red-600' },
};

const ROLE_LABEL: Record<string, string> = {
  admin: 'Administrator',
  fleet_manager: 'Fleet Manager',
  driver: 'Driver',
};

export function AppHeader({ status, appName, environment, version }: AppHeaderProps) {
  const { user, logout } = useAuth();
  const style = STATUS_STYLES[status];

  return (
    <header className="h-16 border-b border-slate-200 bg-white/90 backdrop-blur flex items-center justify-between px-6 sticky top-0 z-10">
      <div className="flex items-center gap-3 min-w-0">
        <span className="text-sm font-semibold text-slate-900 truncate">
          {appName ?? 'Driver Safety & Fleet Management'}
        </span>
        {environment && (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-500">
            {environment} · v{version ?? '?'}
          </span>
        )}
      </div>

      <div className="flex items-center gap-4">
        <div className={`flex items-center gap-2 text-sm font-medium ${style.text}`} role="status">
          <span className={`h-2.5 w-2.5 rounded-full ${style.dot} ${status === 'checking' ? 'animate-pulse' : ''}`} />
          <span className="hidden sm:inline">{style.label}</span>
        </div>

        {user && (
          <div className="flex items-center gap-3 border-l border-slate-200 pl-4">
            <div className="flex items-center gap-2 min-w-0">
              <div className="h-8 w-8 rounded-full bg-brand-100 flex items-center justify-center">
                <ShieldCheck className="h-4 w-4 text-brand-700" />
              </div>
              <div className="hidden md:block leading-tight">
                <p className="text-sm font-medium text-slate-900">{user.username}</p>
                <p className="text-[11px] text-slate-400">{ROLE_LABEL[user.role] ?? user.role}</p>
              </div>
            </div>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
