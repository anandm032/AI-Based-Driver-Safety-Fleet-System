import { useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { AppHeader } from '@/components/layout/AppHeader';
import { Sidebar } from '@/components/layout/Sidebar';
import { NAV_SECTIONS } from '@/components/layout/navigation';
import { StatusPage } from '@/pages/StatusPage';
import { PlaceholderPage } from '@/pages/PlaceholderPage';
import { LoginPage } from '@/pages/LoginPage';
import { DriversPage } from '@/pages/DriversPage';
import { VehiclesPage } from '@/pages/VehiclesPage';
import { JourneysPage } from '@/pages/JourneysPage';
import { HardwarePage } from '@/pages/HardwarePage';
import { GpsPage } from '@/pages/GpsPage';
import { CameraPage } from '@/pages/CameraPage';
import { AlertsPage } from '@/pages/AlertsPage';
import { useBackendHealth } from '@/hooks/useBackendHealth';
import { AuthProvider, useAuth } from '@/context/AuthContext';

function Shell() {
  const { user, loading } = useAuth();
  const [path, setPath] = useState(() => window.location.pathname);
  const [menuOpen, setMenuOpen] = useState(false);
  const { status, health } = useBackendHealth();

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const navigate = (next: string) => {
    window.history.pushState(null, '', next);
    setPath(next);
    setMenuOpen(false);
  };

  const known = NAV_SECTIONS.flatMap((s) => s.items).find((i) => i.path === path);
  const active = known ?? NAV_SECTIONS[0].items[0];

  const page =
    active.path === '/' ? (
      <StatusPage status={status} appName={health?.app_name} version={health?.app_version} />
    ) : active.path === '/drivers' ? (
      <DriversPage />
    ) : active.path === '/vehicles' ? (
      <VehiclesPage />
    ) : active.path === '/journeys' ? (
      <JourneysPage />
    ) : active.path === '/hardware' ? (
      <HardwarePage />
    ) : active.path === '/gps' ? (
      <GpsPage />
    ) : active.path === '/camera' ? (
      <CameraPage />
    ) : active.path === '/alerts' ? (
      <AlertsPage />
    ) : (
      <PlaceholderPage title={active.label} phase={active.phase ?? 0} />
    );

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Desktop sidebar */}
      <div className="hidden lg:block shrink-0">
        <Sidebar activePath={active.path} onNavigate={navigate} />
      </div>

      {/* Mobile sidebar drawer */}
      {menuOpen && (
        <div className="fixed inset-0 z-20 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMenuOpen(false)} />
          <div className="absolute left-0 top-0 h-full shadow-xl">
            <Sidebar activePath={active.path} onNavigate={navigate} onClose={() => setMenuOpen(false)} />
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="lg:hidden">
          <button
            onClick={() => setMenuOpen(true)}
            className="m-3 inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600"
            aria-label="Open menu"
          >
            <Menu className="h-4 w-4" /> Menu
          </button>
        </div>
        <AppHeader
          status={status}
          appName={health?.app_name}
          environment={health?.environment}
          version={health?.app_version}
        />
        <main className="flex-1 overflow-y-auto p-6">
          {loading ? (
            <p className="text-sm text-slate-500">Restoring session…</p>
          ) : user ? (
            page
          ) : (
            <LoginPage />
          )}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}
