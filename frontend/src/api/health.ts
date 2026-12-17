import { apiClient } from './client';
import type {
  HealthCheckResponse,
  DatabaseHealthResponse,
  SystemStatusResponse,
} from '../types/health';

export async function fetchServiceHealth(): Promise<HealthCheckResponse> {
  return apiClient<HealthCheckResponse>('/health');
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthResponse> {
  return apiClient<DatabaseHealthResponse>('/health/db');
}

export async function fetchSystemStatus(): Promise<SystemStatusResponse> {
  return apiClient<SystemStatusResponse>('/health/system');
}
