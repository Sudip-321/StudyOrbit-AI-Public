export interface HealthCheckResponse {
  status: 'healthy' | 'degraded' | 'offline';
  service: string;
  version: string;
  environment: string;
  uptime_seconds: number;
  timestamp: string;
}

export interface DatabaseHealthResponse {
  status: 'connected' | 'unreachable';
  database: string;
  host: string;
  port: number;
  database_name: string;
  latency_ms?: number | null;
  error?: string | null;
  timestamp: string;
}

export interface AIProviderConfig {
  configured_provider: 'gemini' | 'openai' | string;
  gemini_model: string;
  gemini_key_configured: boolean;
  openai_model: string;
  openai_key_configured: boolean;
}

export interface SystemStatusResponse {
  status: 'healthy' | 'degraded' | 'offline';
  service: string;
  version: string;
  environment: string;
  uptime_seconds: number;
  timestamp: string;
  database: DatabaseHealthResponse;
  ai_provider: AIProviderConfig;
}
