import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AiAgentsPage } from '../pages/AiAgentsPage';
import { WorkflowGraphView } from '../components/agents/WorkflowGraphView';
import { WorkflowResultModal } from '../components/agents/WorkflowResultModal';
import { ToastProvider } from '../context/ToastContext';
import { workflowsApi } from '../api/workflows';

// Mock workflowsApi
vi.mock('../api/workflows', () => ({
  workflowsApi: {
    getAgentStatuses: vi.fn(),
    getProviderHealth: vi.fn(),
    listWorkflows: vi.fn(),
    startWorkflow: vi.fn(),
    retryWorkflow: vi.fn(),
    cancelWorkflow: vi.fn(),
    getInteractiveGraph: vi.fn(),
    adminGetAgentStatuses: vi.fn(),
    adminGetProviderHealth: vi.fn(),
    adminListWorkflows: vi.fn(),
    adminGetInteractiveGraph: vi.fn(),
    adminLaunchDemoWorkflow: vi.fn(),
    adminRetryWorkflow: vi.fn(),
  },
}));

const mockAgentStatuses = [
  {
    agent_id: 'supervisor',
    name: 'Supervisor Agent',
    role_title: 'Workflow Orchestrator',
    responsibility: 'Classifies student intent, validates dynamic routing, and coordinates specialized agents.',
    icon_name: 'Cpu',
    status: 'idle',
    last_duration_ms: 12,
    action_summary: 'Identified student intent as study_plan.',
    total_executions: 5,
  },
  {
    agent_id: 'syllabus',
    name: 'Syllabus Agent',
    role_title: 'Academic Curriculum Grounding',
    responsibility: 'Retrieves confirmed curricula, chapters, topics, prerequisites, and marks weightage.',
    icon_name: 'BookOpen',
    status: 'completed',
    last_duration_ms: 25,
    action_summary: 'Retrieved confirmed curriculum from PostgreSQL.',
    total_executions: 4,
  },
  {
    agent_id: 'planner',
    name: 'Study Planner Agent',
    role_title: 'Adaptive Scheduling',
    responsibility: 'Generates personalized daily and weekly study routines respecting capacity constraints.',
    icon_name: 'Calendar',
    status: 'completed',
    last_duration_ms: 45,
    action_summary: 'Generated study schedule proposal.',
    total_executions: 3,
  },
];

const mockGraphData = {
  workflow_id: 'wf-1234',
  workflow_type: 'study_plan',
  status: 'completed',
  nodes: [
    { id: 'supervisor', label: 'Supervisor Agent', agent_name: 'supervisor', status: 'completed', icon: 'Cpu', duration_ms: 12, position: { x: 350, y: 40 } },
    { id: 'syllabus', label: 'Syllabus Agent', agent_name: 'syllabus', status: 'completed', icon: 'BookOpen', duration_ms: 25, position: { x: 150, y: 140 } },
    { id: 'planner', label: 'Study Planner Agent', agent_name: 'planner', status: 'completed', icon: 'Calendar', duration_ms: 45, position: { x: 150, y: 360 } },
  ],
  edges: [
    { id: 'e1', source: 'supervisor', target: 'syllabus', label: 'Curriculum', is_active: true },
    { id: 'e2', source: 'syllabus', target: 'planner', label: 'Topics', is_active: true },
  ],
  current_agent: 'finalize',
  execution_trace: [],
};

const mockWorkflowResponse = {
  workflow_id: 'wf-test-555',
  user_id: 1,
  workflow_type: 'study_plan',
  status: 'completed' as const,
  total_tokens: 120,
  estimated_cost_usd: 0.0001,
  retry_count: 0,
  created_at: new Date().toISOString(),
  execution_steps: [
    { step_number: 1, agent_name: 'supervisor', status: 'completed', duration_ms: 10, tokens_used: 0, started_at: new Date().toISOString() },
    { step_number: 2, agent_name: 'planner', status: 'completed', duration_ms: 30, tokens_used: 0, started_at: new Date().toISOString() },
  ],
  final_result: {
    study_plan: {
      title: 'Operating Systems Study Plan',
      total_study_hours: 6.0,
      total_sessions: 4,
      daily_target_hours: 3.0,
      workload_feasibility: 'Optimal',
      sessions: [
        { day_name: 'Day 1 (Monday)', time_slot: '17:00 - 18:00', topic_title: 'CPU Scheduling', subject_name: 'Operating Systems', difficulty: 'medium', duration_minutes: 60 },
      ],
    },
  },
};

describe('Phase 5: Multi-Agent AI Engine & Command Center', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (workflowsApi.getAgentStatuses as any).mockResolvedValue(mockAgentStatuses);
    (workflowsApi.adminGetAgentStatuses as any).mockResolvedValue(mockAgentStatuses);
    (workflowsApi.getProviderHealth as any).mockResolvedValue({
      provider: 'gemini',
      model: 'gemini-3.8-flash',
      is_configured: true,
      status: 'online',
    });
    (workflowsApi.adminGetProviderHealth as any).mockResolvedValue({
      provider: 'gemini',
      model: 'gemini-3.8-flash',
      is_configured: true,
      status: 'connected',
    });
    (workflowsApi.listWorkflows as any).mockResolvedValue([mockWorkflowResponse]);
    (workflowsApi.adminListWorkflows as any).mockResolvedValue([mockWorkflowResponse]);
    (workflowsApi.getInteractiveGraph as any).mockResolvedValue(mockGraphData);
    (workflowsApi.adminGetInteractiveGraph as any).mockResolvedValue(mockGraphData);
  });

  it('renders AI Agent Command Center with agent cards and health info', async () => {
    render(
      <ToastProvider>
        <AiAgentsPage />
      </ToastProvider>
    );

    expect(screen.getByText('AI Agent Command Center')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText('Supervisor Agent').length).toBeGreaterThan(0);
      expect(screen.getAllByText('Syllabus Agent').length).toBeGreaterThan(0);
      expect(screen.getAllByText('Study Planner Agent').length).toBeGreaterThan(0);
    });
  });

  it('allows clicking an agent card to inspect its real-time telemetry', async () => {
    render(
      <ToastProvider>
        <AiAgentsPage />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getAllByText('Supervisor Agent').length).toBeGreaterThan(0);
    });

    const card = screen.getByTestId('agent-card-syllabus');
    fireEvent.click(card);

    await waitFor(() => {
      expect(screen.getAllByText('Academic Curriculum Grounding').length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText('Retrieved confirmed curriculum from PostgreSQL.')).toBeInTheDocument();
    });
  });

  it('opens WorkflowLauncherModal on clicking Launch Demonstration', async () => {
    render(
      <ToastProvider>
        <AiAgentsPage />
      </ToastProvider>
    );

    const launchBtn = screen.getByText('Launch Demonstration');
    fireEvent.click(launchBtn);

    await waitFor(() => {
      expect(screen.getByText('Launch Multi-Agent Demonstration')).toBeInTheDocument();
      expect(screen.getByText('Curriculum Study Plan Demo')).toBeInTheDocument();
    });
  });

  it('renders untruncated interactive graph nodes and edges in WorkflowGraphView', () => {
    render(
      <WorkflowGraphView
        nodes={mockGraphData.nodes}
        edges={mockGraphData.edges}
        selectedNodeId="supervisor"
        onSelectNode={vi.fn()}
        workflowStatus="completed"
      />
    );

    expect(screen.getByText('Supervisor Agent')).toBeInTheDocument();
    expect(screen.getByText('Syllabus Agent')).toBeInTheDocument();
    expect(screen.getByText('Study Planner Agent')).toBeInTheDocument();
    expect(screen.getByTitle('Fit Graph to Screen')).toBeInTheDocument();
    expect(screen.getAllByText('completed').length).toBeGreaterThan(0);
  });

  it('renders WorkflowResultModal with study plan sessions and collaboration trace', () => {
    render(
      <WorkflowResultModal
        workflow={mockWorkflowResponse}
        isOpen={true}
        onClose={vi.fn()}
      />
    );

    expect(screen.getByText('Individual Agent Step Latencies')).toBeInTheDocument();
    expect(screen.getByText('Operating Systems Study Plan')).toBeInTheDocument();
    expect(screen.getByText('CPU Scheduling')).toBeInTheDocument();
    expect(screen.getByText('17:00 - 18:00')).toBeInTheDocument();
  });

  it('renders quiz assessment in WorkflowResultModal and toggles answer keys', () => {
    const quizWorkflow = {
      ...mockWorkflowResponse,
      workflow_type: 'assessment',
      final_result: {
        title: 'CPU Scheduling Quiz',
        questions: [
          { id: 1, type: 'mcq', prompt: 'Which scheduling algorithm prevents starvation?', difficulty: 'medium', options: ['Round Robin', 'Priority without Aging'] },
        ],
        answer_keys_protected: [
          { question_id: 1, correct_answer: 'Round Robin', explanation: 'Round Robin ensures bounded wait times.' },
        ],
      },
    };

    render(
      <WorkflowResultModal
        workflow={quizWorkflow}
        isOpen={true}
        onClose={vi.fn()}
      />
    );

    expect(screen.getByText('CPU Scheduling Quiz')).toBeInTheDocument();
    expect(screen.getByText('Which scheduling algorithm prevents starvation?')).toBeInTheDocument();

    const revealBtn = screen.getByText('Reveal Answer Keys');
    fireEvent.click(revealBtn);

    expect(screen.getByText('Answer: Round Robin')).toBeInTheDocument();
    expect(screen.getByText('Round Robin ensures bounded wait times.')).toBeInTheDocument();
  });
});
