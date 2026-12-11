import { useEffect, useState } from 'react';
import { fetchHealth, type HealthResponse } from '@/lib/healthApi';

export type ConnectionStatus = 'checking' | 'online' | 'offline';

/**
 * Polls the backend /health endpoint. Returns the status plus the latest
 * successful health payload. `paused` lets tests or error screens stop polling.
 */
export function useBackendHealth(paused = false): {
  status: ConnectionStatus;
  health: HealthResponse | null;
} {
  const [status, setStatus] = useState<ConnectionStatus>('checking');
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    if (paused) return;

    const controller = new AbortController();
    let cancelled = false;

    const check = async () => {
      try {
        const data = await fetchHealth(controller.signal);
        if (cancelled) return;
        setHealth(data);
        setStatus('online');
      } catch {
        if (cancelled) return;
        setStatus('offline');
      }
    };

    check();
    const interval = setInterval(check, 10_000);
    return () => {
      cancelled = true;
      controller.abort();
      clearInterval(interval);
    };
  }, [paused]);

  return { status, health };
}
