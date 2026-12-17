import { apiClient } from './client';

export interface AgentCardStatus {
  agent_id: string;
  name: string;
  role_title: string;
  responsibility: string;
  icon_name: string;
  status: 'idle' | 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  last_execution_status?: 'never_run' | 'completed' | 'failed' | 'cancelled' | 'running' | string;
  current_workflow_id?: string | null;
  last_active_at?: string | null;
  last_duration_ms: number;
  action_summary: string;
  total_executions: number;
}

export interface AgentExecutionStep {
  step_number: number;
  agent_name: string;
  status: string;
  action_summary?: string;
  duration_ms: number;
  tokens_used: number;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface WorkflowStatusResponse {
  workflow_id: string;
  user_id: number;
  workflow_type: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  summary?: string;
  total_tokens: number;
  estimated_cost_usd: number;
  error_category?: string | null;
  error_message?: string | null;
  retry_count: number;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  total_duration_ms?: number | null;
  execution_steps: AgentExecutionStep[];
  final_result?: any;
}

export interface InteractiveGraphNode {
  id: string;
  label: string;
  agent_name: string;
  status: string;
  icon: string;
  action_summary?: string;
  duration_ms: number;
  position: { x: number; y: number };
}

export interface InteractiveGraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  animated?: boolean;
  is_active?: boolean;
  is_conditional?: boolean;
}

export interface InteractiveGraphResponse {
  workflow_id: string;
  workflow_type: string;
  status: string;
  nodes: InteractiveGraphNode[];
  edges: InteractiveGraphEdge[];
  current_agent?: string | null;
  execution_trace: any[];
}

export interface WorkflowStartPayload {
  workflow_type: string;
  request_text: string;
  subject_id?: number | null;
  topic_id?: number | null;
  parameters?: Record<string, any>;
}

export const workflowsApi = {
  startWorkflow: (payload: WorkflowStartPayload) =>
    apiClient<WorkflowStatusResponse>('/workflows/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listWorkflows: (skip = 0, limit = 20) =>
    apiClient<WorkflowStatusResponse[]>(`/workflows?skip=${skip}&limit=${limit}`),

  getWorkflowStatus: (workflowId: string) =>
    apiClient<WorkflowStatusResponse>(`/workflows/${workflowId}`),

  cancelWorkflow: (workflowId: string) =>
    apiClient<WorkflowStatusResponse>(`/workflows/${workflowId}/cancel`, {
      method: 'POST',
    }),

  retryWorkflow: (workflowId: string) =>
    apiClient<WorkflowStatusResponse>(`/workflows/${workflowId}/retry`, {
      method: 'POST',
    }),

  getAgentStatuses: () =>
    apiClient<AgentCardStatus[]>('/workflows/agents/status'),

  getInteractiveGraph: (workflowId: string) =>
    apiClient<InteractiveGraphResponse>(`/workflows/${workflowId}/graph`),

  getProviderHealth: () =>
    apiClient<{ provider: string; model: string; is_configured: boolean; status: string }>(
      '/workflows/provider/health'
    ),

  // Admin-Only System Monitoring & Curated Demonstration Endpoints
  adminGetAgentStatuses: () =>
    apiClient<AgentCardStatus[]>('/admin/workflows/agents/status'),

  adminListWorkflows: (skip = 0, limit = 25) =>
    apiClient<WorkflowStatusResponse[]>(`/admin/workflows?skip=${skip}&limit=${limit}`),

  adminGetInteractiveGraph: (workflowId = 'live') =>
    apiClient<InteractiveGraphResponse>(`/admin/workflows/${workflowId}/graph`),

  adminGetProviderHealth: () =>
    apiClient<{ provider: string; model: string; is_configured: boolean; status: string }>(
      '/admin/workflows/provider/health'
    ),

  adminLaunchDemoWorkflow: (payload: WorkflowStartPayload) =>
    apiClient<WorkflowStatusResponse>('/admin/workflows/demonstrate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  adminRetryWorkflow: (workflowId: string) =>
    apiClient<WorkflowStatusResponse>(`/admin/workflows/${workflowId}/retry`, {
      method: 'POST',
    }),
};
