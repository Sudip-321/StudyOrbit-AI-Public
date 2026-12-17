import React, { useState, useEffect, useCallback } from 'react';
import {
  Cpu,
  BookOpen,
  TrendingUp,
  Calendar,
  RotateCw,
  CheckCircle2,
  FileText,
  GraduationCap,
  HelpCircle,
  Target,
  Play,
  Activity,
  Layers,
  RefreshCw,
  Eye,
  ShieldCheck,
  Clock,
} from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useToast } from '../context/ToastContext';
import {
  workflowsApi,
  AgentCardStatus,
  WorkflowStatusResponse,
  InteractiveGraphResponse,
  WorkflowStartPayload,
} from '../api/workflows';
import { WorkflowGraphView } from '../components/agents/WorkflowGraphView';
import { WorkflowLauncherModal } from '../components/agents/WorkflowLauncherModal';
import { WorkflowResultModal } from '../components/agents/WorkflowResultModal';

const AGENT_ICON_MAP: Record<string, React.FC<{ className?: string }>> = {
  Cpu,
  BookOpen,
  TrendingUp,
  Calendar,
  RotateCw,
  CheckCircle2,
  FileText,
  GraduationCap,
  HelpCircle,
  Target,
};

interface AiAgentsPageProps {
  adminMode?: boolean;
}

const formatDuration = (ms?: number | null) => {
  if (typeof ms !== 'number' || ms <= 0) return '—';
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)}s`;
  return `${ms}ms`;
};

const formatLastExecBadge = (status?: string) => {
  switch (status) {
    case 'completed':
      return {
        label: 'Completed',
        classes: 'bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-500/30',
      };
    case 'failed':
      return {
        label: 'Failed',
        classes: 'bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-500/30',
      };
    case 'running':
      return {
        label: 'Running',
        classes: 'bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-500/30',
      };
    case 'cancelled':
      return {
        label: 'Cancelled',
        classes: 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700',
      };
    default:
      return {
        label: 'Never Run',
        classes: 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700',
      };
  }
};

export const AiAgentsPage: React.FC<AiAgentsPageProps> = ({ adminMode = true }) => {
  const { showToast } = useToast();

  const [agentCards, setAgentCards] = useState<AgentCardStatus[]>([]);
  const [graphData, setGraphData] = useState<InteractiveGraphResponse | null>(null);
  const [selectedWorkflowId, setSelectedWorkflowId] = useState<string>('');
  const [activeWorkflow, setActiveWorkflow] = useState<WorkflowStatusResponse | null>(null);
  const [pastWorkflows, setPastWorkflows] = useState<WorkflowStatusResponse[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>('supervisor');
  const [providerHealth, setProviderHealth] = useState<{
    provider: string;
    model: string;
    is_configured: boolean;
    status: string;
  } | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [isLaunching, setIsLaunching] = useState(false);
  const [isLauncherOpen, setIsLauncherOpen] = useState(false);
  const [isResultOpen, setIsResultOpen] = useState(false);
  const [resultWorkflow, setResultWorkflow] = useState<WorkflowStatusResponse | null>(null);

  const fetchGraphForWorkflow = useCallback(
    async (wfId: string) => {
      try {
        const g = adminMode
          ? await workflowsApi.adminGetInteractiveGraph(wfId || 'live')
          : await workflowsApi.getInteractiveGraph(wfId || 'live');
        setGraphData(g);
      } catch (err) {
        console.error('Failed to load workflow graph:', err);
      }
    },
    [adminMode]
  );

  const loadData = useCallback(async () => {
    try {
      const [cards, health, workflows] = await Promise.all([
        adminMode ? workflowsApi.adminGetAgentStatuses() : workflowsApi.getAgentStatuses(),
        adminMode ? workflowsApi.adminGetProviderHealth() : workflowsApi.getProviderHealth(),
        adminMode ? workflowsApi.adminListWorkflows(0, 20) : workflowsApi.listWorkflows(0, 20),
      ]);

      setAgentCards(cards);
      setProviderHealth(health);
      setPastWorkflows(workflows);

      const targetWf =
        workflows.find((w) => w.workflow_id === selectedWorkflowId) || workflows[0] || null;

      if (targetWf) {
        setActiveWorkflow(targetWf);
        if (!selectedWorkflowId) {
          setSelectedWorkflowId(targetWf.workflow_id);
        }
        await fetchGraphForWorkflow(targetWf.workflow_id);
      } else {
        setActiveWorkflow(null);
        await fetchGraphForWorkflow('live');
      }
    } catch (err: any) {
      console.error('Error loading agent telemetry:', err);
      showToast(
        'error',
        'Unable to Load System Telemetry',
        err.message || 'Unable to connect to StudyOrbit system telemetry.'
      );
    } finally {
      setIsLoading(false);
    }
  }, [adminMode, fetchGraphForWorkflow, selectedWorkflowId, showToast]);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 15000);
    return () => clearInterval(timer);
  }, [loadData]);

  const handleSelectWorkflow = async (wfId: string) => {
    setSelectedWorkflowId(wfId);
    const matched = pastWorkflows.find((w) => w.workflow_id === wfId) || null;
    setActiveWorkflow(matched);
    await fetchGraphForWorkflow(wfId || 'live');
  };

  const handleLaunchWorkflow = async (payload: WorkflowStartPayload) => {
    setIsLaunching(true);
    try {
      const started = adminMode
        ? await workflowsApi.adminLaunchDemoWorkflow(payload)
        : await workflowsApi.startWorkflow(payload);
      setActiveWorkflow(started);
      setSelectedWorkflowId(started.workflow_id);
      setResultWorkflow(started);
      setIsLauncherOpen(false);
      setIsResultOpen(true);

      showToast(
        'success',
        'Demonstration Executed',
        `Completed ${started.execution_steps.length} orchestrated steps for ${payload.workflow_type.replace('_', ' ')}.`
      );

      await loadData();
    } catch (err: any) {
      showToast(
        'error',
        'Workflow Failed',
        err.message || 'Error occurred during multi-agent execution.'
      );
    } finally {
      setIsLaunching(false);
    }
  };

  const handleRetryWorkflow = async (workflowId: string) => {
    try {
      const retried = adminMode
        ? await workflowsApi.adminRetryWorkflow(workflowId)
        : await workflowsApi.retryWorkflow(workflowId);
      setActiveWorkflow(retried);
      setSelectedWorkflowId(retried.workflow_id);
      setResultWorkflow(retried);
      showToast('success', 'Workflow Replayed', `Executed replay ${retried.workflow_id.slice(0, 8)}.`);
      await loadData();
    } catch (err: any) {
      showToast('error', 'Replay Failed', err.message || 'Could not replay workflow.');
    }
  };

  const selectedAgentInfo = agentCards.find((a) => a.agent_id === selectedNodeId);

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Admin Command Center Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              AI Agent Command Center
            </h2>
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-500/30">
              <ShieldCheck className="w-3 h-3" />
              Student PII Redacted
            </span>
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Internal multi-agent monitoring, live LangGraph orchestration inspection, and non-sensitive system demonstrations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {providerHealth && (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs text-slate-700 dark:text-slate-300 shadow-sm">
              <span
                className={`w-2 h-2 rounded-full ${
                  providerHealth.status === 'connected'
                    ? 'bg-emerald-500 animate-pulse'
                    : providerHealth.status === 'configured'
                    ? 'bg-amber-500'
                    : 'bg-rose-500'
                }`}
              />
              <span className="font-medium capitalize">
                {providerHealth.provider} ({providerHealth.model})
              </span>
            </div>
          )}

          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            disabled={isLoading}
            className="gap-2 text-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsLauncherOpen(true)}
            className="gap-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs shadow-sm"
          >
            <Play className="w-3.5 h-3.5 fill-white" />
            Launch Demonstration
          </Button>
        </div>
      </div>

      {/* Interactive Workflow Graph & Run Selector */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Layers className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <span>Interactive Multi-Agent Graph Visualization</span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {pastWorkflows.length > 0 && (
              <select
                aria-label="Select workflow execution to inspect"
                value={selectedWorkflowId}
                onChange={(e) => handleSelectWorkflow(e.target.value)}
                className="bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 dark:text-slate-200 focus:outline-none focus:border-indigo-500"
              >
                {pastWorkflows.map((wf) => (
                  <option key={wf.workflow_id} value={wf.workflow_id}>
                    {wf.workflow_type.replace('_', ' ')} • {wf.workflow_id.slice(0, 8)} ({wf.status})
                  </option>
                ))}
              </select>
            )}

            {activeWorkflow && (
              <>
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-mono text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                  <Clock className="w-3 h-3 text-indigo-500" />
                  Total Duration: {formatDuration(activeWorkflow.total_duration_ms)}
                </span>
                <button
                  onClick={() => {
                    setResultWorkflow(activeWorkflow);
                    setIsResultOpen(true);
                  }}
                  className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold flex items-center gap-1.5"
                >
                  <Eye className="w-3.5 h-3.5" />
                  Inspect Run Details
                </button>
              </>
            )}
          </div>
        </div>

        {graphData ? (
          <WorkflowGraphView
            nodes={graphData.nodes}
            edges={graphData.edges}
            selectedNodeId={selectedNodeId}
            onSelectNode={setSelectedNodeId}
            workflowStatus={activeWorkflow?.status || 'idle'}
          />
        ) : (
          <div className="h-64 rounded-2xl bg-slate-50 dark:bg-slate-900/40 border border-slate-200 dark:border-slate-800 flex items-center justify-center text-slate-500 text-sm">
            Loading Multi-Agent Graph...
          </div>
        )}
      </div>

      {/* Selected Agent Inspector Panel */}
      {selectedAgentInfo && (
        <div className="bg-white dark:bg-slate-900/90 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400">
                {React.createElement(AGENT_ICON_MAP[selectedAgentInfo.icon_name] || Cpu, {
                  className: 'w-5 h-5',
                })}
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-bold text-base text-slate-900 dark:text-white">
                    {selectedAgentInfo.name}
                  </h3>
                  <span className="text-xs font-mono text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-500/10 px-2 py-0.5 rounded">
                    {selectedAgentInfo.role_title}
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
                  {selectedAgentInfo.responsibility}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs">
              <div>
                <span className="text-slate-500">Executions: </span>
                <span className="font-mono font-bold text-slate-800 dark:text-slate-200">
                  {selectedAgentInfo.total_executions}
                </span>
              </div>
              <div>
                <span className="text-slate-500">Last Step Latency: </span>
                <span className="font-mono font-bold text-slate-800 dark:text-slate-200">
                  {formatDuration(selectedAgentInfo.last_duration_ms)}
                </span>
              </div>
              <Badge variant={selectedAgentInfo.status === 'running' ? 'secondary' : 'outline'}>
                Current: {selectedAgentInfo.status}
              </Badge>
              <span
                className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${
                  formatLastExecBadge(selectedAgentInfo.last_execution_status).classes
                }`}
              >
                Last Run: {formatLastExecBadge(selectedAgentInfo.last_execution_status).label}
              </span>
            </div>
          </div>

          <div className="pt-3 text-xs text-slate-600 dark:text-slate-300">
            <span className="font-semibold text-slate-500 dark:text-slate-400">Last Recorded Action: </span>
            <span className="font-mono text-slate-800 dark:text-slate-200">
              {selectedAgentInfo.action_summary}
            </span>
          </div>
        </div>
      )}

      {/* 10 Specialized Agents Roster Grid */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
            <Cpu className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <span>Specialized Multi-Agent Roster ({agentCards.length} Agents)</span>
          </div>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Individual agent step telemetry
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5">
          {agentCards.map((agent) => {
            const IconComponent = AGENT_ICON_MAP[agent.icon_name] || Cpu;
            const isSelected = selectedNodeId === agent.agent_id;
            const lastBadge = formatLastExecBadge(agent.last_execution_status);

            return (
              <div
                key={agent.agent_id}
                data-testid={`agent-card-${agent.agent_id}`}
                onClick={() => setSelectedNodeId(agent.agent_id)}
                className={`cursor-pointer rounded-2xl border p-4 transition-all duration-150 bg-white dark:bg-slate-900/80 hover:shadow-md ${
                  isSelected
                    ? 'border-indigo-500 ring-2 ring-indigo-500/30 bg-indigo-50/30 dark:bg-indigo-950/20'
                    : 'border-slate-200 dark:border-slate-800 hover:border-indigo-300 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-3 gap-2">
                  <div className="p-2 rounded-xl bg-indigo-50 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 shrink-0">
                    <IconComponent className="w-4 h-4" />
                  </div>
                  <div className="flex items-center gap-1.5 flex-wrap justify-end">
                    <span
                      className={`text-[10px] font-mono px-2 py-0.5 rounded-full capitalize border ${
                        agent.status === 'running'
                          ? 'bg-amber-50 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-500/30 animate-pulse'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      {agent.status}
                    </span>
                    <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${lastBadge.classes}`}>
                      {lastBadge.label}
                    </span>
                  </div>
                </div>

                <div className="font-bold text-sm text-slate-900 dark:text-slate-100 leading-snug">
                  {agent.name}
                </div>
                <div className="text-[11px] font-medium text-indigo-600 dark:text-indigo-400 mt-0.5">
                  {agent.role_title}
                </div>
                <div className="text-[11px] text-slate-600 dark:text-slate-400 mt-2 line-clamp-2 leading-relaxed">
                  {agent.responsibility}
                </div>

                <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800/80 flex items-center justify-between text-[10px] text-slate-500 dark:text-slate-400">
                  <span>
                    Runs: <strong className="text-slate-800 dark:text-slate-200">{agent.total_executions}</strong>
                  </span>
                  <span className="font-mono">
                    {agent.last_duration_ms > 0 ? `${agent.last_duration_ms}ms` : '—'}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* System-Wide Execution History (Privacy Protected) */}
      {pastWorkflows.length > 0 && (
        <div className="space-y-3 pt-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
              <Activity className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
              <span>Workflow Execution History (Privacy Sanitized)</span>
            </div>
            <span className="text-xs text-slate-500 dark:text-slate-400 font-mono">
              {pastWorkflows.length} recorded
            </span>
          </div>

          <div className="border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto bg-white dark:bg-slate-900/50 shadow-sm">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800 uppercase font-semibold">
                <tr>
                  <th className="p-3">Workflow ID</th>
                  <th className="p-3">Type</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Agents Invoked</th>
                  <th className="p-3">Total Duration</th>
                  <th className="p-3">Tokens</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800/60">
                {pastWorkflows.map((wf) => (
                  <tr key={wf.workflow_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/30 transition">
                    <td className="p-3 font-mono text-slate-700 dark:text-slate-300">
                      {wf.workflow_id.slice(0, 8)}...
                    </td>
                    <td className="p-3 font-semibold capitalize text-slate-900 dark:text-slate-200">
                      {wf.workflow_type.replace('_', ' ')}
                    </td>
                    <td className="p-3">
                      <Badge
                        variant={wf.status === 'completed' ? 'default' : 'secondary'}
                        className="text-[10px]"
                      >
                        {wf.status}
                      </Badge>
                    </td>
                    <td className="p-3 font-mono text-indigo-600 dark:text-indigo-300">
                      {wf.execution_steps.length} steps
                    </td>
                    <td className="p-3 font-mono text-slate-700 dark:text-slate-300">
                      {formatDuration(wf.total_duration_ms)}
                    </td>
                    <td className="p-3 font-mono text-slate-500 dark:text-slate-400">
                      {wf.total_tokens}
                    </td>
                    <td className="p-3 text-right space-x-2">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setResultWorkflow(wf);
                          setIsResultOpen(true);
                        }}
                        className="text-indigo-600 dark:text-indigo-400 hover:text-indigo-700 text-xs"
                      >
                        Inspect Trace
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRetryWorkflow(wf.workflow_id)}
                        className="text-slate-600 dark:text-slate-400 text-xs"
                      >
                        Replay
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Modals */}
      <WorkflowLauncherModal
        isOpen={isLauncherOpen}
        onClose={() => setIsLauncherOpen(false)}
        onLaunch={handleLaunchWorkflow}
        isLaunching={isLaunching}
      />

      <WorkflowResultModal
        workflow={resultWorkflow}
        isOpen={isResultOpen}
        onClose={() => setIsResultOpen(false)}
        onRetry={handleRetryWorkflow}
      />
    </div>
  );
};
