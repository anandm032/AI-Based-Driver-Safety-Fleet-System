import { X } from 'lucide-react';
import { NAV_SECTIONS, type NavItem } from './navigation';

interface SidebarProps {
  activePath: string;
  onNavigate: (path: string) => void;
  /** Mobile: called when the user dismisses the drawer. */
  onClose?: () => void;
}

function NavButton({ item, active, onNavigate }: { item: NavItem; active: boolean; onNavigate: () => void }) {
  const Icon = item.icon;
  return (
    <button
      onClick={onNavigate}
      className={`w-full flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
        active
          ? 'bg-brand-600 text-white font-medium'
          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
      }`}
    >
      <Icon className="h-4 w-4 shrink-0" />
      <span className="flex-1 text-left">{item.label}</span>
      {item.phase && !active && (
        <span
          className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
            active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-400'
          }`}
        >
          P{item.phase}
        </span>
      )}
    </button>
  );
}

export function Sidebar({ activePath, onNavigate, onClose }: SidebarProps) {
  return (
    <aside className="h-full w-64 bg-white border-r border-slate-200 flex flex-col">
      <div className="h-16 flex items-center gap-3 px-5 border-b border-slate-200">
        <div className="h-8 w-8 rounded-lg bg-brand-600 flex items-center justify-center">
          <svg viewBox="0 0 24 24" className="h-5 w-5 text-white" fill="currentColor" aria-hidden>
            <path d="M12 2 4 5v6c0 5.25 3.4 10.15 8 11 4.6-.85 8-5.75 8-11V5l-8-3Zm-1.2 13.5-3-3 1.4-1.4 1.6 1.6 4-4L16.2 10l-5.4 5.5Z" />
          </svg>
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900 truncate">Driver Safety</p>
          <p className="text-xs text-slate-400">Fleet Management</p>
        </div>
        {onClose && (
          <button onClick={onClose} className="ml-auto text-slate-400 hover:text-slate-600 lg:hidden" aria-label="Close menu">
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-5">
        {NAV_SECTIONS.map((section) => (
          <div key={section.title}>
            <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {section.title}
            </p>
            <div className="space-y-0.5">
              {section.items.map((item) => (
                <NavButton
                  key={item.path}
                  item={item}
                  active={activePath === item.path}
                  onNavigate={() => onNavigate(item.path)}
                />
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-slate-200">
        <p className="text-xs text-slate-400 leading-relaxed">
          B.Tech final-year project prototype. Features arrive phase by phase — badges show the phase that adds each module.
        </p>
      </div>
    </aside>
  );
}
