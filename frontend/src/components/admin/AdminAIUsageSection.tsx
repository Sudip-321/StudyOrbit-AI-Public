import React, { useEffect, useState } from 'react';
import { Activity, AlertOctagon, Cpu, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { EmptyState } from '../ui/EmptyState';
import { useToast } from '../../context/ToastContext';
import { adminApi, type AdminAIUsageDetailResponse } from '../../api/admin';

export const AdminAIUsageSection: React.FC = () => {
  const { showToast } = useToast();
  const [days, setDays] = useState<number | 'all'>(30);
  const [usage, setUsage] = useState<AdminAIUsageDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadUsage = async (windowVal: number | 'all' = days) => {
    setIsLoading(true);
    try {
      const res = await adminApi.getAIUsageDetail(windowVal);
      setUsage(res);
    } catch (err: any) {
      showToast('error', 'AI Usage Load Failed', err.message || 'Unable to load AI usage metrics.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadUsage(days);
  }, [days]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Activity className="h-4 w-4 text-indigo-500" />
            AI Agent Executions, Tokens & Provider Diagnostics
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Verified execution telemetry from PostgreSQL. Provider API keys and secrets are never exposed.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={String(days)}
            onChange={(e) => setDays(e.target.value === 'all' ? 'all' : Number(e.target.value))}
            className="h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold"
          >
            <option value="7">Last 7 Days</option>
            <option value="30">Last 30 Days</option>
            <option value="90">Last 90 Days</option>
            <option value="all">All Time</option>
          </select>
          <Button variant="outline" size="sm" onClick={() => loadUsage(days)} isLoading={isLoading}>
            <RefreshCw className="h-3.5 w-3.5 mr-1" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Top Honest KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5">
          <span className="text-xs font-semibold text-slate-500">AI Requests / Success Rate</span>
          <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {usage ? usage.total_requests : isLoading ? '...' : 0}
          </p>
          <p className="text-[11px] text-emerald-600 font-semibold mt-1">
            {usage ? `${usage.success_rate}% succeeded (${usage.succeeded_requests})` : '—'}
          </p>
        </Card>

        <Card className="p-5">
          <span className="text-xs font-semibold text-slate-500">Avg Execution Duration</span>
          <p className="text-2xl font-extrabold text-indigo-600 mt-2">
            {usage ? `${usage.avg_latency_ms} ms` : isLoading ? '...' : '0 ms'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            Provider errors: {usage?.provider_errors_count ?? 0} | Rate limits: {usage?.rate_limit_errors_count ?? 0}
          </p>
        </Card>

        <Card className="p-5">
          <span className="text-xs font-semibold text-slate-500">Provider-Reported Tokens</span>
          <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {usage?.token_metadata_available && usage.total_tokens !== null
              ? usage.total_tokens?.toLocaleString()
              : 'Not available'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            {usage?.token_metadata_available
              ? `In: ${usage.input_tokens?.toLocaleString() ?? 0} • Out: ${usage.output_tokens?.toLocaleString() ?? 0}`
              : 'Shown only when returned by LLM API'}
          </p>
        </Card>

        <Card className="p-5">
          <span className="text-xs font-semibold text-slate-500">Estimated API Spend</span>
          <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {usage?.pricing_available && usage.estimated_cost_usd != null
              ? `$${usage.estimated_cost_usd.toFixed(4)}`
              : 'Not available'}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            {usage?.pricing_available ? 'Based on recorded provider cost' : 'Verified pricing unavailable'}
          </p>
        </Card>
      </div>

      {usage?.metadata_note && (
        <div className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 text-xs text-slate-600 dark:text-slate-300">
          {usage.metadata_note}
        </div>
      )}

      {/* Agent Execution Chart */}
      <Card className="p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="h-4 w-4 text-indigo-500" />
            Executions by AI Agent
          </h4>
        </div>

        {usage && usage.agent_breakdown.length > 0 ? (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={usage.agent_breakdown}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="agent_name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="succeeded" name="Succeeded" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="failed" name="Failed" fill="#f43f5e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <EmptyState
            icon={Cpu}
            title="No AI agent executions in selected window"
            description="Run a study planner, tutor, syllabus analysis, or assessment workflow to observe live metrics."
          />
        )}
      </Card>

      {/* Provider & Rate-Limit Errors */}
      <Card className="p-6 space-y-4">
        <h4 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <AlertOctagon className="h-4 w-4 text-rose-500" />
          Recent Provider & Rate-Limit Errors
        </h4>
        {usage && usage.recent_errors.length > 0 ? (
          <div className="space-y-2">
            {usage.recent_errors.map((err) => (
              <div
                key={err.id}
                className="p-3 rounded-xl border border-rose-200/70 dark:border-rose-900/40 bg-rose-50/40 dark:bg-rose-950/15 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900 dark:text-white">{err.agent_name}</span>
                    {err.is_rate_limit && (
                      <Badge variant="destructive" size="sm">Rate Limit / Quota</Badge>
                    )}
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{err.error_message}</p>
                </div>
                <span className="text-[11px] text-slate-400 shrink-0">
                  {new Date(err.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">No provider or rate-limit errors recorded in this window.</p>
        )}
      </Card>
    </div>
  );
};
