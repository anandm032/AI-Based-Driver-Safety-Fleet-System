export interface HealthResponse {
  status: string;
  app_name: string;
  app_version: string;
  environment: string;
  timestamp: number;
}

import { apiRequest } from './apiClient';

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/health', { signal, auth: false });
}
