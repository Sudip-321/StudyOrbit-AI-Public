import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { KnowledgeGraphPage } from '../pages/KnowledgeGraphPage';
import { ExamSurvivalPage } from '../pages/ExamSurvivalPage';
import { FocusTimerPage } from '../pages/FocusTimerPage';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { ToastProvider } from '../context/ToastContext';
import { AuthProvider } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';
import {
  knowledgeGraphApi,
  examSurvivalApi,
  pastPapersApi,
  focusModeApi,
  KnowledgeGraphData,
} from '../api/phase10';
import { subjectsApi } from '../api/subjects';
import { plannerApi } from '../api/planner';
import { documentsApi } from '../api/documents';
import { adminApi } from '../api/admin';
import { authApi } from '../api/auth';
import { workflowsApi } from '../api/workflows';

const mockGraph: KnowledgeGraphData = {
  algorithm_version: '10.0.0',
  total_nodes_in_curriculum: 2,
  displayed_nodes_count: 2,
  is_truncated_subgraph: false,
  nodes: [
    {
      id: 1,
      node_key: 'topic:10',
      node_type: 'topic',
      title: 'Binary Trees',
      description: 'Tree structures and traversals',
      subject_id: 5,
      subject_code: 'CS301',
      subject_name: 'Data Structures',
      topic_id: 10,
      origin: 'confirmed_syllabus',
      verification_status: 'confirmed',
      metadata: {},
      learning_state: 'Developing Understanding',
      estimated_mastery_percent: 65,
      evidence_confidence: 'Moderate evidence',
    },
    {
      id: 2,
      node_key: 'topic:11',
      node_type: 'topic',
      title: 'AVL Balanced Trees',
      description: 'Height-balanced BST',
      subject_id: 5,
      subject_code: 'CS301',
      subject_name: 'Data Structures',
      topic_id: 11,
      origin: 'confirmed_syllabus',
      verification_status: 'confirmed',
      metadata: {},
      learning_state: 'Not Started',
      estimated_mastery_percent: null,
      evidence_confidence: 'Insufficient evidence',
    },
  ],
  relationships: [
    {
      id: 100,
      source_node_id: 1,
      target_node_id: 2,
      source_title: 'Binary Trees',
      target_title: 'AVL Balanced Trees',
      relationship_type: 'prerequisite_of',
      direction: 'directed',
      origin: 'ai_suggested',
      verification_status: 'pending_review',
      rationale: 'Balanced BSTs build directly on binary tree traversals.',
      created_at: '2026-12-03T08:00:00Z',
      updated_at: '2026-12-03T08:00:00Z',
    },
  ],
  pending_suggestions_count: 1,
  subjects_available: [{ id: 5, code: 'CS301', name: 'Data Structures' }],
};

describe('Phase 10 – Knowledge Graph, Exam Survival Mode, Past Papers & Focus Workspace', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('renders KnowledgeGraphPage with zoom/filter controls, node details, and Learning Path generator', async () => {
    vi.spyOn(knowledgeGraphApi, 'getGraph').mockResolvedValue(mockGraph);
    vi.spyOn(knowledgeGraphApi, 'getNodeDetails').mockResolvedValue({
      node: mockGraph.nodes[0],
      prerequisites: [],
      unlocks: [mockGraph.nodes[1]],
      related_concepts: [],
      relevant_documents: [{ id: 1, filename: 'ds_notes.pdf', file_type: 'pdf', page_count: 12 }],
      learning_evidence: {
        learning_state: 'Developing Understanding',
        estimated_mastery_percent: 65,
        evidence_confidence: 'Moderate evidence',
        evidence_reason: 'Based on 4 quiz questions.',
      },
      revision_recommendations: [],
      relationships: mockGraph.relationships,
    });
    vi.spyOn(knowledgeGraphApi, 'generateLearningPath').mockResolvedValue({
      id: 9,
      goal_title: 'CS301 Path',
      total_estimated_minutes: 105,
      steps: [
        {
          step_order: 1,
          node_id: 1,
          topic_id: 10,
          title: 'Binary Trees',
          subject_name: 'CS301: Data Structures',
          unit_number: 1,
          difficulty: 'medium',
          estimated_minutes: 45,
          is_completed: false,
          learning_state: 'Developing Understanding',
          evidence_confidence: 'Moderate evidence',
          prerequisite_titles: [],
          incomplete_prerequisite_titles: [],
          reason: 'Foundational tree concept.',
        },
      ],
      cycles_detected: [],
      warnings: [],
      status: 'draft',
      created_at: '2026-12-03T08:00:00Z',
    });

    const navMock = vi.fn();
    render(
      <ToastProvider>
        <KnowledgeGraphPage onNavigate={navMock} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Academic Knowledge Graph')).toBeInTheDocument();
      expect(screen.getAllByText('Binary Trees').length).toBeGreaterThan(0);
    });

    // Wait for node details panel action button after getNodeDetails resolves
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Explain with AI Tutor/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Explain with AI Tutor/i }));
    expect(navMock).toHaveBeenCalledWith('tutor');

    // Switch to Intelligent Learning Path tab and generate
    fireEvent.click(screen.getByRole('button', { name: /Intelligent Learning Path/i }));
    fireEvent.click(screen.getByRole('button', { name: /Generate Learning Path/i }));
    await waitFor(() => {
      expect(screen.getByText('Foundational tree concept.')).toBeInTheDocument();
    });
  });

  it('renders ExamSurvivalPage with emergency strategy, past paper recurrence, and revision kit', async () => {
    vi.spyOn(examSurvivalApi, 'getConfig').mockResolvedValue({
      timezone: 'Asia/Kolkata',
      default_daily_hours: 4,
      default_preferred_periods: ['morning', 'evening'],
      preferred_language: 'english',
      academic_system: 'semester',
      today_local: '2026-12-03',
      examinations: [{ id: 1, subject_id: 5, title: 'DS End Sem', exam_type: 'semester', exam_date: '2026-12-05', exam_time: '09:00', days_remaining: 2 }],
      subjects: [{ id: 5, code: 'CS301', name: 'Data Structures', units: [] }],
      analyzed_past_papers: [],
    });
    vi.spyOn(examSurvivalApi, 'listPlans').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'listAnalyses').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'getRecurring').mockResolvedValue({
      total_unique_papers: 3,
      total_extracted_questions: 12,
      repeated_questions: [],
      recurring_topics: [
        { topic_label: 'Binary Trees', appeared_in_papers: 3, total_papers: 3, evidence_label: 'Binary Trees appeared in 3 of the 3 uploaded examination paper(s).' },
      ],
      marks_distribution: [],
      year_wise_coverage: [],
      disclaimer: 'Observed historical patterns only.',
    });
    vi.spyOn(examSurvivalApi, 'listRevisionKits').mockResolvedValue([]);

    render(
      <ToastProvider>
        <ExamSurvivalPage onNavigate={vi.fn()} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Exam Survival Mode')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Previous Exam Papers/i }));
    await waitFor(() => {
      expect(screen.getByText(/Binary Trees appeared in 3 of the 3 uploaded examination paper/i)).toBeInTheDocument();
    });
  });

  it('renders upgraded FocusTimerPage with objective, quick notes, and Daily Productivity tab', async () => {
    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([]);
    vi.spyOn(plannerApi, 'listSessions').mockResolvedValue([]);
    vi.spyOn(plannerApi, 'listFocusLogs').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(focusModeApi, 'getWorkspace').mockResolvedValue({
      today: '2026-12-03',
      planned_minutes_today: 90,
      recorded_active_minutes_today: 45,
      focus_history: [],
      daily_tasks: [{ id: 1, title: 'Revise Binary Trees', start_time: '16:00', end_time: '17:00', planned_duration_minutes: 60, actual_duration_minutes: 45, status: 'completed' }],
      revision_reminders: [],
      upcoming_deadlines: [],
      recent_notes: [],
    });

    render(
      <ToastProvider>
        <FocusTimerPage onNavigate={vi.fn()} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Master|Derive banker/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Daily Productivity/i }));
    await waitFor(() => {
      expect(screen.getByText('Revise Binary Trees')).toBeInTheDocument();
      expect(screen.getByText('90m')).toBeInTheDocument();
      expect(screen.getByText('45m')).toBeInTheDocument();
    });
  });

  it('renders Phase 10 aggregate operational telemetry on AdminDashboardPage', async () => {
    localStorage.setItem('studyorbit_tokens', JSON.stringify({ access_token: 'adm.tok', refresh_token: 'adm.ref' }));
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: false,
      registration_enabled: true,
    });
    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 1,
      email: 'admin@studyorbit.ai',
      full_name: 'Admin',
      role: 'admin',
      is_active: true,
      is_email_verified: true,
      onboarding_completed: true,
      created_at: '2026-12-03T00:00:00Z',
    });
    vi.spyOn(adminApi, 'getSystemStats').mockResolvedValue({
      total_users: 6, total_students: 2, total_admins: 4, active_users: 6, inactive_users: 0,
      completed_onboarding_count: 2, database_connected: true, database_latency_ms: 4,
      backend_version: '1.0.0', backend_system_health: 'Healthy', database_name: 'studyorbit_db',
      server_time: '2026-12-03T14:00:00Z', recent_students: [],
    });
    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({ users: [], total: 0, page: 1, limit: 10, pages: 1 });
    vi.spyOn(adminApi, 'getAIMonitoring').mockResolvedValue({
      total_workflows: 4, successful_workflows: 4, failed_workflows: 0, running_workflows: 0,
      cancelled_workflows: 0, total_tokens_consumed: 200, estimated_total_cost_usd: 0.01,
      ai_provider: 'gemini', ai_model: 'gemini-3.1-flash-lite-preview', provider_connectivity: 'connected',
      agent_telemetry: [], recent_error_categories: {},
    });
    vi.spyOn(adminApi, 'getSchedulingMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getTutorMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getAssessmentMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getLearningTwinMonitoring').mockResolvedValue(null as any);
    vi.spyOn(workflowsApi, 'adminGetAgentStatuses').mockResolvedValue([]);
    vi.spyOn(workflowsApi, 'adminGetProviderHealth').mockResolvedValue({
      provider: 'gemini',
      model: 'gemini-3.1-flash-lite-preview',
      is_configured: true,
      status: 'connected',
    });
    vi.spyOn(workflowsApi, 'adminListWorkflows').mockResolvedValue([]);
    vi.spyOn(workflowsApi, 'adminGetInteractiveGraph').mockResolvedValue({
      workflow_id: 'live',
      workflow_type: 'study_plan',
      status: 'idle',
      nodes: [],
      edges: [],
      execution_trace: [],
    });
    vi.spyOn(adminApi, 'getPhase10Monitoring').mockResolvedValue({
      knowledge_graphs_generated: 5,
      graph_generation_failures: 0,
      relationship_validation_failures: 1,
      total_graph_nodes: 42,
      total_graph_relationships: 55,
      learning_paths_generated: 3,
      exam_survival_plans_generated: 4,
      revision_kits_generated: 2,
      past_paper_analyses: 6,
      extracted_past_questions: 48,
      advanced_focus_sessions: 9,
      related_workflow_executions: 5,
      privacy_notice: 'Zero student PII exposed.',
    });

    render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <AdminDashboardPage initialTab="ai-monitoring" />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );

    const heading = await screen.findByRole('heading', {
      name: /Knowledge Graph, Exam Survival & Focus Operations/i,
    });
    expect(heading).toBeInTheDocument();
    expect(screen.getByText(/Nodes: 42 • Edges: 55/i)).toBeInTheDocument();
    expect(screen.getByText(/Paths Generated: 3/i)).toBeInTheDocument();
    expect(screen.getByText('4 / 2')).toBeInTheDocument();
    expect(screen.getByText(/Focus Sessions: 9/i)).toBeInTheDocument();
    expect(screen.getByText(/Questions Extracted: 48/i)).toBeInTheDocument();
  });

  it('supports direct past paper upload, validation, selection, analysis history, and subject reload in ExamSurvivalPage', async () => {
    vi.spyOn(examSurvivalApi, 'getConfig').mockResolvedValue({
      timezone: 'Asia/Kolkata',
      default_daily_hours: 4,
      default_preferred_periods: ['morning', 'evening'],
      preferred_language: 'english',
      academic_system: 'semester',
      today_local: '2026-12-04',
      examinations: [],
      subjects: [
        { id: 10, code: 'BTCS704', name: 'Deep Learning', units: [] },
        { id: 11, code: 'BTCS705', name: 'Distributed Systems', units: [] },
      ],
      analyzed_past_papers: [],
    });
    vi.spyOn(examSurvivalApi, 'listPlans').mockResolvedValue([]);
    vi.spyOn(examSurvivalApi, 'listRevisionKits').mockResolvedValue([]);

    const uploadedDoc = {
      id: 42,
      user_id: 1,
      subject_id: 10,
      filename: 'btcs704_may2024.pdf',
      stored_filename: 'uuid_btcs704_may2024.pdf',
      file_type: 'pdf',
      mime_type: 'application/pdf',
      file_hash: 'abc123def456',
      extracted_char_count: 850,
      file_size_bytes: 1024,
      page_count: 3,
      status: 'completed',
      is_scanned: false,
      extraction_metadata: {},
      created_at: '2026-12-04T10:00:00Z',
      updated_at: '2026-12-04T10:00:00Z',
    };

    const getDocsSpy = vi
      .spyOn(documentsApi, 'getDocuments')
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([uploadedDoc]);

    const uploadSpy = vi.spyOn(documentsApi, 'uploadDocument').mockResolvedValue(uploadedDoc);

    const analyzedRecord = {
      id: 77,
      document_id: 42,
      document_name: 'btcs704_may2024.pdf',
      subject_id: 10,
      paper_classification: 'university_previous',
      exam_year: '2024',
      exam_session: 'May',
      extraction_status: 'completed',
      extraction_note: "Extracted 1 question(s) from 'btcs704_may2024.pdf'.",
      questions_extracted_count: 1,
      questions: [
        {
          id: 501,
          document_id: 42,
          document_name: 'btcs704_may2024.pdf',
          subject_id: 10,
          topic_id: 90,
          question_number: 'Q1.',
          question_text: 'Explain Backpropagation Through Time with unfolded steps.',
          marks: 10,
          marks_display: '10',
          exam_year: '2024',
          topic_label: 'Backpropagation Through Time',
          source_page: 2,
        },
      ],
      created_at: '2026-12-04T10:05:00Z',
    };

    const analyzeSpy = vi.spyOn(pastPapersApi, 'analyzePaper').mockResolvedValue(analyzedRecord);
    const listAnalysesSpy = vi
      .spyOn(pastPapersApi, 'listAnalyses')
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([analyzedRecord])
      .mockRejectedValueOnce(new Error('Network timeout loading papers'));

    vi.spyOn(pastPapersApi, 'getRecurring').mockResolvedValue({
      total_unique_papers: 1,
      total_extracted_questions: 1,
      repeated_questions: [],
      recurring_topics: [
        {
          topic_label: 'Backpropagation Through Time',
          appeared_in_papers: 1,
          total_papers: 1,
          evidence_label: 'Appeared in 1/1 papers',
        },
      ],
      marks_distribution: [],
      year_wise_coverage: [],
      disclaimer: 'Observed historical patterns only.',
    });

    render(
      <ToastProvider>
        <ExamSurvivalPage onNavigate={vi.fn()} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Exam Survival Mode')).toBeInTheDocument();
    });

    // Open Previous Exam Papers tab
    fireEvent.click(screen.getByRole('button', { name: /Previous Exam Papers/i }));

    // Initially empty library: Analyze Paper is disabled and guidance is visible
    const analyzeBtn = screen.getByRole('button', { name: /Analyze Paper/i });
    expect(analyzeBtn).toBeDisabled();
    expect(screen.getByText(/No analyzed question papers yet/i)).toBeInTheDocument();

    const fileInput = screen.getByLabelText(/Upload examination paper file/i) as HTMLInputElement;

    // 1. Reject unsupported file format cleanly
    const badFile = new File(['hello'], 'notes.png', { type: 'image/png' });
    fireEvent.change(fileInput, { target: { files: [badFile] } });
    await waitFor(() => {
      const alerts = screen.getAllByRole('alert');
      expect(alerts.some((a) => /Unsupported file format/i.test(a.textContent || ''))).toBe(true);
    });
    expect(uploadSpy).not.toHaveBeenCalled();

    // 2. Reject oversized file (> 20 MB)
    const hugeFile = new File(['x'], 'huge_paper.pdf', { type: 'application/pdf' });
    Object.defineProperty(hugeFile, 'size', { value: 21 * 1024 * 1024 });
    fireEvent.change(fileInput, { target: { files: [hugeFile] } });
    await waitFor(() => {
      const alerts = screen.getAllByRole('alert');
      expect(alerts.some((a) => /exceeds the 20 MB/i.test(a.textContent || ''))).toBe(true);
    });
    expect(uploadSpy).not.toHaveBeenCalled();

    // 3. Valid upload refreshes dropdown, auto-selects uploaded file, and enables Analyze Paper
    const validPdf = new File(['%PDF-1.4 exam'], 'btcs704_may2024.pdf', { type: 'application/pdf' });
    fireEvent.change(fileInput, { target: { files: [validPdf] } });

    await waitFor(() => {
      expect(uploadSpy).toHaveBeenCalledWith(validPdf, 10);
      expect(getDocsSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText(/btcs704_may2024\.pdf \(PDF • 3p\)/i)).toBeInTheDocument();
      expect(analyzeBtn).not.toBeDisabled();
    });

    // Set year and click Analyze Paper
    fireEvent.change(screen.getByLabelText(/Exam Year/i), { target: { value: '2024' } });
    fireEvent.click(analyzeBtn);

    await waitFor(() => {
      expect(analyzeSpy).toHaveBeenCalledWith({
        document_id: 42,
        subject_id: 10,
        paper_classification: 'university_previous',
        exam_year: '2024',
      });
      expect(screen.getByText(/Saved Paper Analysis History \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Explain Backpropagation Through Time with unfolded steps\./i)).toBeInTheDocument();
      expect(screen.getByText(/10 marks/i)).toBeInTheDocument();
      expect(screen.getByText(/p\.2/i)).toBeInTheDocument();
    });

    // 4. Changing subject triggers reload and displays error state gracefully if request fails
    fireEvent.change(screen.getByLabelText(/^Subject$/i), { target: { value: '11' } });
    await waitFor(() => {
      expect(listAnalysesSpy).toHaveBeenCalledWith(11);
      expect(screen.getByText(/Network timeout loading papers/i)).toBeInTheDocument();
    });
  });

  it('builds a realistic survival plan when subjects have ISO string exam_date and deduplicates StrictMode load error notifications', async () => {
    vi.spyOn(examSurvivalApi, 'getConfig').mockResolvedValueOnce({
      timezone: 'Asia/Kolkata',
      default_daily_hours: 4,
      default_preferred_periods: ['morning', 'evening'],
      preferred_language: 'english',
      academic_system: 'semester',
      today_local: '2026-12-06',
      examinations: [
        {
          id: 7,
          subject_id: 10,
          title: 'Deep Learning Semester Exam',
          exam_type: 'semester',
          exam_date: '2026-12-10',
          exam_time: '09:30',
          days_remaining: 4,
        },
      ],
      subjects: [
        { id: 10, code: 'BTCS704', name: 'Deep Learning', exam_date: '2026-12-10', units: [] },
      ],
      analyzed_past_papers: [],
    });
    vi.spyOn(examSurvivalApi, 'listPlans').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'listAnalyses').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'getRecurring').mockResolvedValue({
      total_unique_papers: 0,
      total_extracted_questions: 0,
      repeated_questions: [],
      recurring_topics: [],
      marks_distribution: [],
      year_wise_coverage: [],
      disclaimer: 'Observed historical patterns only.',
    });
    vi.spyOn(examSurvivalApi, 'listRevisionKits').mockResolvedValue([]);
    const genPlanSpy = vi.spyOn(examSurvivalApi, 'generatePlan').mockResolvedValue({
      id: 99,
      title: 'Exam Survival Plan: Deep Learning Semester Exam',
      examination_id: 7,
      study_plan_id: 55,
      window_type: '48h',
      is_hypothetical_deadline: false,
      exam_date: '2026-12-10',
      exam_time: '09:30',
      hours_remaining: 96,
      available_study_hours: 8,
      preferred_language: 'english',
      explanation_depth: 'exam_focused',
      revision_approach: 'balanced',
      priority_topics: [
        {
          topic_id: 1,
          subject_code: 'BTCS704',
          title: 'Backpropagation',
          estimated_minutes: 60,
          priority_score: 88,
          priority_label: 'critical',
          reason: 'Core exam topic.',
        },
      ],
      proposed_sessions: [
        {
          subject_id: 10,
          topic_id: 1,
          title: 'BTCS704: Backpropagation (Concept Revision)',
          scheduled_date: '2026-12-06',
          start_time: '18:00',
          end_time: '19:00',
          planned_duration_minutes: 60,
        },
      ],
      unscheduled_topics: [],
      limitations: [],
      past_paper_summary: { total_unique_papers: 0, recurring_topics_count: 0 },
      readiness: { readiness_percent: 45 },
      status: 'pending_review',
      disclaimer: 'Preparation guidance only.',
      created_at: '2026-12-06T12:00:00Z',
    });

    render(
      <ToastProvider>
        <ExamSurvivalPage onNavigate={vi.fn()} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Build Realistic Survival Plan/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Build Realistic Survival Plan/i }));

    await waitFor(() => {
      expect(genPlanSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Exam Survival Plan: Deep Learning Semester Exam/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Backpropagation/i).length).toBeGreaterThan(0);
    });

    // Now verify StrictMode double-mount failure produces at most ONE error toast alert
    vi.restoreAllMocks();
    vi.spyOn(examSurvivalApi, 'getConfig').mockRejectedValue(new Error('HTTP 500 Internal Server Error'));
    vi.spyOn(examSurvivalApi, 'listPlans').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'listAnalyses').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'getRecurring').mockResolvedValue(null as any);
    vi.spyOn(examSurvivalApi, 'listRevisionKits').mockResolvedValue([]);

    render(
      <React.StrictMode>
        <ToastProvider>
          <ExamSurvivalPage onNavigate={vi.fn()} />
        </ToastProvider>
      </React.StrictMode>
    );

    await waitFor(() => {
      const errorAlerts = screen
        .getAllByRole('alert')
        .filter((el) => /Failed to Load Exam Survival/i.test(el.textContent || ''));
      expect(errorAlerts).toHaveLength(1);
    });
  });
});
