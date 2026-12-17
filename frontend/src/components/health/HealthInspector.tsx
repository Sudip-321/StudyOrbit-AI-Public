import React, { useState } from 'react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  Activity,
  Database,
  Bot,
  RefreshCw,
  Code,
  ShieldAlert,
} from 'lucide-react';
import type { SystemStatusResponse, DatabaseHealthResponse, HealthCheckResponse } from '../../types/health';
import { fetchServiceHealth, fetchDatabaseHealth, fetchSystemStatus } from '../../api/health';

interface HealthInspectorProps {
  systemStatus: SystemStatusResponse | null;
  onRefresh: () => void;
  isLoading: boolean;
}

export const HealthInspector: React.FC<HealthInspectorProps> = ({
  systemStatus,
  onRefresh,
  isLoading,
}) => {
  const [activeTabResponse, setActiveTabResponse] = useState<unknown>(systemStatus);
  const [lastCheckType, setLastCheckType] = useState<string>('Aggregated Diagnostics');
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [showRawJson, setShowRawJson] = useState<boolean>(false);

  const handleServiceHealthCheck = async () => {
    setActionLoading(true);
    setLastCheckType('Service Liveness (GET /api/v1/health)');
    try {
      const res: HealthCheckResponse = await fetchServiceHealth();
      setActiveTabResponse(res);
    } catch (err: unknown) {
      setActiveTabResponse({ error: err instanceof Error ? err.message : 'Failed to reach API' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleDatabaseHealthCheck = async () => {
    setActionLoading(true);
    setLastCheckType('Database Ping (GET /api/v1/health/db)');
    try {
      const res: DatabaseHealthResponse = await fetchDatabaseHealth();
      setActiveTabResponse(res);
    } catch (err: unknown) {
      setActiveTabResponse({ error: err instanceof Error ? err.message : 'Database ping request failed' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleFullStatusCheck = async () => {
    setActionLoading(true);
    setLastCheckType('Full System Status (GET /api/v1/health/system)');
    try {
      const res: SystemStatusResponse = await fetchSystemStatus();
      setActiveTabResponse(res);
      onRefresh();
    } catch (err: unknown) {
      setActiveTabResponse({ error: err instanceof Error ? err.message : 'Diagnostics failed' });
    } finally {
      setActionLoading(false);
    }
  };

  const dbStatus = systemStatus?.database?.status;
  const isDbConnected = dbStatus === 'connected';

  return (
    <section className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Activity className="h-5 w-5 text-indigo-400" />
            System & Database Health Inspector
          </h2>
          <p className="text-sm text-slate-400">
            Real-time telemetry probing API liveness, PostgreSQL connection pooling, and AI provider configurations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={handleServiceHealthCheck}
            isLoading={actionLoading}
            className="text-xs"
          >
            Probe API
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDatabaseHealthCheck}
            isLoading={actionLoading}
            className="text-xs"
          >
            Ping Database
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleFullStatusCheck}
            isLoading={isLoading || actionLoading}
            className="text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1" />
            Full Diagnostic
          </Button>
        </div>
      </div>

      {/* Grid of 3 Telemetry Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Card 1: API Liveness */}
        <Card className="border-slate-800 bg-slate-900/50 hover:border-slate-700 transition-all">
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Core Service
              </span>
              {systemStatus ? (
                <Badge variant="success">Online</Badge>
              ) : (
                <Badge variant="destructive">Offline</Badge>
              )}
            </div>
            <CardTitle className="text-lg flex items-center gap-2 mt-2">
              <Activity className="h-4 w-4 text-indigo-400" />
              FastAPI Gateway
            </CardTitle>
            <CardDescription>
              Uptime: {systemStatus?.uptime_seconds ? `${systemStatus.uptime_seconds}s` : 'Unknown'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Service:</span>
              <span className="font-mono text-slate-200">{systemStatus?.service || 'studyorbit-api'}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Version:</span>
              <span className="font-mono text-slate-200">v{systemStatus?.version || '0.1.0'}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Environment:</span>
              <span className="capitalize text-slate-200">{systemStatus?.environment || 'development'}</span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-slate-400">Base Path:</span>
              <span className="font-mono text-indigo-400">/api/v1</span>
            </div>
          </CardContent>
        </Card>

        {/* Card 2: PostgreSQL Database */}
        <Card className="border-slate-800 bg-slate-900/50 hover:border-slate-700 transition-all">
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Data Persistence
              </span>
              {isDbConnected ? (
                <Badge variant="success">Connected</Badge>
              ) : (
                <Badge variant="warning">Disconnected</Badge>
              )}
            </div>
            <CardTitle className="text-lg flex items-center gap-2 mt-2">
              <Database className="h-4 w-4 text-sky-400" />
              PostgreSQL
            </CardTitle>
            <CardDescription>
              ORM: SQLAlchemy 2.0 • Migrations: Alembic
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Database Engine:</span>
              <span className="font-mono text-slate-200">{systemStatus?.database?.database || 'postgresql'}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Host & Port:</span>
              <span className="font-mono text-slate-200">
                {systemStatus?.database?.host || 'localhost'}:{systemStatus?.database?.port || 5432}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Target Schema:</span>
              <span className="font-mono text-slate-200">{systemStatus?.database?.database_name || 'studyorbit_db'}</span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-slate-400">Ping Latency:</span>
              <span className="font-mono font-medium text-emerald-400">
                {systemStatus?.database?.latency_ms !== null && systemStatus?.database?.latency_ms !== undefined
                  ? `${systemStatus.database.latency_ms} ms`
                  : 'N/A (Offline)'}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Card 3: AI Provider */}
        <Card className="border-slate-800 bg-slate-900/50 hover:border-slate-700 transition-all">
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Agentic Orchestration
              </span>
              <Badge variant="info">
                {systemStatus?.ai_provider?.configured_provider?.toUpperCase() || 'GEMINI'}
              </Badge>
            </div>
            <CardTitle className="text-lg flex items-center gap-2 mt-2">
              <Bot className="h-4 w-4 text-violet-400" />
              LangGraph + LLM
            </CardTitle>
            <CardDescription>
              Configurable Provider (Gemini / OpenAI)
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Active Provider:</span>
              <span className="font-mono font-semibold text-violet-300 capitalize">
                {systemStatus?.ai_provider?.configured_provider || 'gemini'}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">Gemini Model:</span>
              <span className="font-mono text-slate-200">
                {systemStatus?.ai_provider?.gemini_model || 'gemini-3.1-flash-lite-preview'}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/60">
              <span className="text-slate-400">OpenAI Model:</span>
              <span className="font-mono text-slate-200">
                {systemStatus?.ai_provider?.openai_model || 'gpt-4o-mini'}
              </span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-slate-400">Key Configured:</span>
              <span className="font-mono text-slate-200">
                {systemStatus?.ai_provider?.gemini_key_configured || systemStatus?.ai_provider?.openai_key_configured
                  ? 'Configured in .env'
                  : 'Pending .env key'}
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Database Offline Warning / Diagnostic guidance banner if unreachable */}
      {!isDbConnected && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-amber-200 flex items-start gap-3">
          <ShieldAlert className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
          <div className="text-xs space-y-1">
            <p className="font-semibold text-amber-300">
              Database Connection Status: Gracefully Degraded (PostgreSQL Not Running or Unreachable)
            </p>
            <p className="text-slate-300">
              The backend FastAPI server is healthy and responding properly. When you are ready to persist data,
              ensure PostgreSQL is running on <code className="bg-slate-900 px-1 py-0.5 rounded text-indigo-300">localhost:5432</code> and update your credentials in <code className="bg-slate-900 px-1 py-0.5 rounded text-indigo-300">backend/.env</code>.
            </p>
            {systemStatus?.database?.error && (
              <p className="text-[11px] text-amber-400/90 font-mono mt-1 break-all">
                Connection Notice: {systemStatus.database.error}
              </p>
            )}
          </div>
        </div>
      )}

      {/* Interactive Telemetry Inspector View */}
      <Card className="border-slate-800 bg-slate-900/40">
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <div>
            <CardTitle className="text-sm font-medium text-slate-300 flex items-center gap-2">
              <Code className="h-4 w-4 text-indigo-400" />
              Live Endpoint Response Inspector: {lastCheckType}
            </CardTitle>
            <CardDescription className="text-xs">
              Direct JSON payload returned by FastAPI health check handlers
            </CardDescription>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowRawJson(!showRawJson)}
            className="text-xs text-slate-400 hover:text-slate-200"
          >
            {showRawJson ? 'Hide Raw Details' : 'View Raw Payload'}
          </Button>
        </CardHeader>
        {showRawJson && (
          <CardContent>
            <pre className="rounded-lg bg-slate-950 p-4 text-xs font-mono text-emerald-400 overflow-x-auto border border-slate-800/80 max-h-64">
              {JSON.stringify(activeTabResponse || systemStatus, null, 2)}
            </pre>
          </CardContent>
        )}
      </Card>
    </section>
  );
};
