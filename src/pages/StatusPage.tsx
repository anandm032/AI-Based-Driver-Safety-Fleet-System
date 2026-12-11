import { ExternalLink } from 'lucide-react';
import { NAV_SECTIONS } from '@/components/layout/navigation';
import type { ConnectionStatus } from '@/hooks/useBackendHealth';

interface Phase {
  number: number;
  title: string;
  done: boolean;
}

const PHASES_1_TO_8: Phase[] = [
  { number: 1, title: 'Project foundation — scaffold, config, logging, health checks', done: true },
  { number: 2, title: 'Database and backend architecture — models, schemas, CRUD services', done: false },
  { number: 3, title: 'Driver management — registration, IDs, authentication', done: false },
  { number: 4, title: 'Vehicle management — registration, assignment, availability', done: false },
  { number: 5, title: 'Journey management — lifecycle, pre-trip checks, history', done: false },
  { number: 6, title: 'ESP32 hardware architecture — HAL, serial protocol, simulator', done: false },
  { number: 7, title: 'Alcohol screening — MQ-3 sessions, thresholds, journey approval', done: false },
  { number: 8, title: 'GPS and speed monitoring — location history, speed alerts', done: false },
];

const PHASES_9_TO_16: Phase[] = [
  { number: 9, title: 'AI camera foundation — OpenCV, YOLO loading, thresholds', done: false },
  { number: 10, title: 'Driver behaviour detection — phone, drowsiness, smoking, seatbelt', done: false },
  { number: 11, title: 'Alerts and real-time monitoring — audio, WebSocket, anti-spam', done: false },
  { number: 12, title: 'Violation and scoring engine — penalties, explainable score', done: false },
  { number: 13, title: 'Fleet manager dashboard — live overview and analytics', done: false },
  { number: 14, title: 'Reports and notifications — PDF export, trends', done: false },
  { number: 15, title: 'Consent-based safety sharing — expiry, revocation, access logs', done: false },
  { number: 16, title: 'Final integration and deployment — testing, docs, demo flow', done: false },
];

function PhaseRow({ phase }: { phase: Phase }) {
  return (
    <li className="flex items-start gap-3 py-2">
      <span
        className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
          phase.done ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-400'
        }`}
      >
        {phase.number}
      </span>
      <span className={`text-sm leading-6 ${phase.done ? 'text-slate-900 font-medium' : 'text-slate-500'}`}>
        {phase.title}
      </span>
      {phase.done && (
        <span className="ml-auto rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-600 border border-emerald-200">
          Complete
        </span>
      )}
    </li>
  );
}

interface StatusPageProps {
  status: ConnectionStatus;
  appName?: string;
  version?: string;
}

export function StatusPage({ status, appName, version }: StatusPageProps) {
  return (
    <div className="space-y-8">
      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Frontend</p>
          <p className="mt-2 flex items-center gap-2 text-sm font-medium text-emerald-600">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            React + Vite running
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Backend (FastAPI)</p>
          <p className={`mt-2 flex items-center gap-2 text-sm font-medium ${status === 'online' ? 'text-emerald-600' : 'text-amber-600'}`}>
            <span className={`h-2 w-2 rounded-full ${status === 'online' ? 'bg-emerald-500' : 'bg-amber-400 animate-pulse'}`} />
            {status === 'online' ? 'Connected via /api' : 'Waiting for backend'}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">System</p>
          <p className="mt-2 text-sm font-medium text-slate-700 truncate">
            {appName ?? 'Driver Safety System'} · v{version ?? '?'}
          </p>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">How to connect the backend</h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">
          The preview cannot start a local server, so run the FastAPI backend on your machine to see the status
          pill turn green. From the <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">backend/</code> folder:
        </p>
        <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
{`python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000`}
        </pre>
        <p className="mt-3 text-xs text-slate-400">
          When running locally with the Vite dev server, requests to <code>/api</code> are proxied to
          <code> http://127.0.0.1:8000</code> automatically.
        </p>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Development roadmap</h2>
          <span className="text-xs text-slate-400">1 of 16 phases complete</span>
        </div>
        <div className="mt-4 grid gap-x-10 md:grid-cols-2">
          <ul className="divide-y divide-slate-100">
            {PHASES_1_TO_8.map((p) => <PhaseRow key={p.number} phase={p} />)}
          </ul>
          <ul className="divide-y divide-slate-100">
            {PHASES_9_TO_16.map((p) => <PhaseRow key={p.number} phase={p} />)}
          </ul>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">Planned modules</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {NAV_SECTIONS.flatMap((s) => s.items)
            .filter((item) => item.path !== '/')
            .map((item) => {
              const Icon = item.icon;
              return (
                <span
                  key={item.path}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-500"
                >
                  <Icon className="h-3 w-3" />
                  {item.label}
                </span>
              );
            })}
        </div>
        <a
          href="https://fastapi.tiangolo.com"
          className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
          target="_blank"
          rel="noreferrer"
        >
          API docs (local) <ExternalLink className="h-3 w-3" />
        </a>
      </section>
    </div>
  );
}
