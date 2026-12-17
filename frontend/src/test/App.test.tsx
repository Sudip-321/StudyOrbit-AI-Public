import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { App } from '../App';
import { authApi } from '../api/auth';
import { profileApi } from '../api/profile';
import { adminApi } from '../api/admin';
import { plannerApi } from '../api/planner';
import { tutorApi } from '../api/tutor';
import { documentsApi } from '../api/documents';
import { learningApi } from '../api/learning';
import { assessmentsApi } from '../api/assessments';
import { learningTwinApi } from '../api/learningTwin';
import { examSurvivalApi, knowledgeGraphApi, pastPapersApi } from '../api/phase10';
import { workflowsApi } from '../api/workflows';

describe('StudyOrbit AI Frontend - Phase 3.1 Authentication, Navigation & Role Access', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.location.hash = '';
    localStorage.clear();
  });

  const setupAuthenticatedStudent = () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.access.token', refresh_token: 'mock.refresh.token' })
    );

    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: false,
      registration_enabled: true,
    });
    vi.spyOn(plannerApi, 'getDashboard').mockResolvedValue(null as any);
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listDecks').mockResolvedValue([]);
    vi.spyOn(assessmentsApi, 'getAnalytics').mockResolvedValue(null as any);
    vi.spyOn(learningTwinApi, 'getTwin').mockResolvedValue(null as any);
    vi.spyOn(knowledgeGraphApi, 'getGraph').mockResolvedValue({
      algorithm_version: '10.0.0',
      total_nodes_in_curriculum: 0,
      displayed_nodes_count: 0,
      is_truncated_subgraph: false,
      nodes: [],
      relationships: [],
      pending_suggestions_count: 0,
      subjects_available: [],
      empty_state_message: 'Add subjects or upload syllabi to visualize concepts.',
    });
    vi.spyOn(examSurvivalApi, 'getConfig').mockResolvedValue({
      timezone: 'Asia/Kolkata',
      default_daily_hours: 4,
      default_preferred_periods: ['morning', 'evening'],
      preferred_language: 'english',
      academic_system: 'semester',
      today_local: '2026-12-03',
      examinations: [],
      subjects: [],
      analyzed_past_papers: [],
    });
    vi.spyOn(examSurvivalApi, 'listPlans').mockResolvedValue([]);
    vi.spyOn(examSurvivalApi, 'listRevisionKits').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'listAnalyses').mockResolvedValue([]);
    vi.spyOn(pastPapersApi, 'getRecurring').mockResolvedValue(null as any);

    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 1,
      email: 'sudip.yadav@university.edu',
      full_name: 'Sudip Kumar Yadav',
      role: 'student',
      is_active: true,
      onboarding_completed: true,
      created_at: '2026-11-24T00:00:00Z',
    });

    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 1,
      course: 'B.Tech Computer Science & Engineering',
      university: 'Tribhuvan University / IOE',
      semester: '7th Semester',
      academic_year: 'Final Year',
      target_gpa: 3.85,
      current_gpa: 3.75,
      grading_scale: '4.0',
      daily_available_hours: 4,
      preferred_study_times: ['morning', 'evening'],
      weekly_availability: { Mon: 4, Tue: 4, Wed: 3, Thu: 5, Fri: 3, Sat: 6, Sun: 4 },
      topic_difficulty_preference: 'rigorous',
      learning_goals: ['Pass with distinction'],
      preferred_language: 'en',
      onboarding_completed: true,
      avatar_url: '',
      ai_provider: 'gemini',
      gemini_model: 'gemini-3.1-flash-lite-preview',
      openai_model: 'gpt-4o-mini',
      subjects: [],
    });
  };

  const setupAuthenticatedAdmin = () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.admin.token', refresh_token: 'mock.admin.refresh' })
    );

    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: false,
      registration_enabled: true,
    });
    vi.spyOn(adminApi, 'getAIMonitoring').mockResolvedValue({
      total_workflows: 2,
      successful_workflows: 2,
      failed_workflows: 0,
      running_workflows: 0,
      cancelled_workflows: 0,
      total_tokens_consumed: 100,
      estimated_total_cost_usd: 0.01,
      ai_provider: 'gemini',
      ai_model: 'gemini-3.1-flash-lite-preview',
      provider_connectivity: 'connected',
      agent_telemetry: [],
      recent_error_categories: {},
    });
    vi.spyOn(adminApi, 'getSchedulingMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getTutorMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getAssessmentMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getLearningTwinMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getPhase10Monitoring').mockResolvedValue(null as any);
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

    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 99,
      email: 'admin@studyorbit.ai',
      full_name: 'System Administrator',
      role: 'admin',
      is_active: true,
      onboarding_completed: true,
      created_at: '2026-11-24T00:00:00Z',
    });

    vi.spyOn(adminApi, 'getSystemStats').mockResolvedValue({
      total_users: 25,
      total_students: 24,
      total_admins: 1,
      active_users: 24,
      inactive_users: 1,
      completed_onboarding_count: 18,
      database_connected: true,
      database_latency_ms: 1.25,
      backend_version: '0.1.0',
      backend_system_health: 'healthy',
      database_name: 'studyorbit_db',
      server_time: '2026-11-25T00:00:00Z',
      recent_students: [],
    });

    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({
      users: [
        {
          id: 1,
          email: 'sudip.yadav@university.edu',
          full_name: 'Sudip Kumar Yadav',
          role: 'student',
          is_active: true,
          created_at: '2026-11-24T00:00:00Z',
          course: 'B.Tech CSE',
          university: 'TU / IOE',
          semester: '7th Semester',
          target_gpa: 3.85,
          onboarding_completed: true,
          enrolled_subjects_count: 5,
        },
      ],
      total: 1,
      page: 1,
      limit: 10,
      pages: 1,
    });
  };

  it('unauthenticated users are redirected to login and cannot access protected dashboard', async () => {
    render(<App />);

    await waitFor(() => {
      // Must render Sign in screen, not dashboard
      expect(screen.getByText(/Sign in to StudyOrbit AI/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Sign In to Account/i })).toBeInTheDocument();
    });
  });

  it('renders application navigation sidebar, brand, and verified student dashboard overview', async () => {
    setupAuthenticatedStudent();
    render(<App />);

    await waitFor(() => {
      expect(screen.getAllByText(/StudyOrbit/i).length).toBeGreaterThan(0);
      expect(screen.getAllByText(/Learning Companion/i).length).toBeGreaterThan(0);
    });

    // Sidebar Student Core Nav items
    expect(screen.getByRole('button', { name: /^Dashboard$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Smart Study Planner/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /My Subjects/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /AI Tutor Studio/i })).toBeInTheDocument();

    // Student identity: Sudip Kumar Yadav & initials avatar
    expect(screen.getAllByText(/Sudip Kumar Yadav/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText('SY').length).toBeGreaterThan(0);

    // Default Dashboard content
    expect(screen.getByText(/Welcome back, Sudip/i)).toBeInTheDocument();
  });

  it('navigates seamlessly to Smart Study Planner when clicked by student', async () => {
    setupAuthenticatedStudent();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Smart Study Planner/i })).toBeInTheDocument();
    });

    const plannerBtn = screen.getByRole('button', { name: /Smart Study Planner/i });
    fireEvent.click(plannerBtn);

    await waitFor(
      () => {
        expect(screen.getByText(/Smart Study Planner & Self-Healing Calendar/i)).toBeInTheDocument();
        expect(screen.getByText(/Generate AI Study Plan/i)).toBeInTheDocument();
      },
      { timeout: 6000 }
    );
  });

  it('navigates to AI Tutor Studio and displays personalized subject context', async () => {
    setupAuthenticatedStudent();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /AI Tutor Studio/i })).toBeInTheDocument();
    });

    const tutorBtn = screen.getByRole('button', { name: /AI Tutor Studio/i });
    fireEvent.click(tutorBtn);

    await waitFor(
      () => {
        expect(screen.getByText(/StudyOrbit AI Personal Tutor Studio/i)).toBeInTheDocument();
        expect(screen.getByText(/Active Academic Context/i)).toBeInTheDocument();
      },
      { timeout: 6000 }
    );
  }, 15000);

  it('strictly hides admin navigation from student mode and blocks student admin route attempts', async () => {
    setupAuthenticatedStudent();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Welcome back, Sudip/i)).toBeInTheDocument();
    });

    // In student mode, Admin console items are completely absent
    expect(screen.queryByRole('button', { name: /Admin Overview/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Student Management/i })).not.toBeInTheDocument();

    // Try navigating to admin hash
    window.location.hash = '#/admin';
    fireEvent(window, new HashChangeEvent('hashchange'));

    // Guard redirects back to student dashboard
    await waitFor(() => {
      expect(screen.queryByText(/Institutional Director & Governance Console/i)).not.toBeInTheDocument();
    });
  });

  it('renders dedicated institutional admin layout and directory when logged in as admin', async () => {
    setupAuthenticatedAdmin();
    render(<App />);

    await waitFor(
      () => {
        expect(screen.getByText(/Institutional Director & Governance Console/i)).toBeInTheDocument();
        expect(screen.getAllByText(/Institutional Admin/i).length).toBeGreaterThan(0);
        expect(screen.getByText(/PostgreSQL Verified/i)).toBeInTheDocument();
      },
      { timeout: 6000 }
    );

    // Admin sidebar shows Institutional Control & AI System Monitoring, not student study tools
    expect(screen.getByRole('button', { name: /Admin Overview/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Student Management/i })).toBeInTheDocument();
    expect(screen.getAllByText('AI System Monitoring').length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: /AI Agent Command Center/i })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Smart Study Planner/i })).not.toBeInTheDocument();
  });

  it('Phase 8.3: renders commercial LandingPage, routes Get Started to student registration & removes dev phase labels from Coming Soon and Help/About', async () => {
    window.location.hash = '#/landing';
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Your Entire Academic Journey,/i)).toBeInTheDocument();
      // No fabricated percentages or metrics
      expect(screen.queryByText(/94\.8%/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/MAAS v3\.1/i)).not.toBeInTheDocument();
    });

    // Clicking Get Started goes directly to Create Student Account registration form
    fireEvent.click(screen.getAllByRole('button', { name: /Get Started/i })[0]);
    await waitFor(() => {
      expect(screen.getByText(/Create Student Account/i)).toBeInTheDocument();
    });
  });

  it('Phase 8.3.2: removes Agent Center & Advanced Tools from student navigation, blocks #/agents route & Command Palette', async () => {
    setupAuthenticatedStudent();
    window.location.hash = '#/agents';
    render(<App />);

    // Student attempting #/agents is redirected cleanly to Student Dashboard
    await waitFor(() => {
      expect(screen.getByText('Learn and Organize')).toBeInTheDocument();
      expect(screen.getByText('AI Learning Studio')).toBeInTheDocument();
      expect(screen.getByText('Progress and Productivity')).toBeInTheDocument();
    });

    expect(screen.queryByText('Advanced Tools')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /AI Agent Center/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/AI Agent Command Center/i)).not.toBeInTheDocument();

    // Command Palette excludes internal Agent Center for students
    fireEvent.click(screen.getByTitle(/Search actions, subjects, study tools/i));
    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Type a page, tool, subject/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/AI Agent Center/i)).not.toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });

    // Open Digital Learning Twin -> genuinely implemented functional workspace without Phase numbers
    fireEvent.click(screen.getByRole('button', { name: /Digital Learning Twin/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Digital Learning Twin/i })).toBeInTheDocument();
      expect(screen.queryByText(/Phase [0-9]/i)).not.toBeInTheDocument();
    });

    // Open Knowledge Graph -> genuinely implemented workspace without Phase numbers
    fireEvent.click(screen.getByRole('button', { name: /Knowledge Graph/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Academic Knowledge Graph/i })).toBeInTheDocument();
      expect(screen.queryByText(/Phase [0-9]/i)).not.toBeInTheDocument();
    });

    // Open Exam Survival Mode -> genuinely implemented workspace without Phase numbers
    fireEvent.click(screen.getByRole('button', { name: /Exam Survival Mode/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Exam Survival Mode/i })).toBeInTheDocument();
      expect(screen.queryByText(/Phase [0-9]/i)).not.toBeInTheDocument();
    });

    // Open Help and Support via sidebar
    fireEvent.click(screen.getByRole('button', { name: /Help and Support/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Help and Support/i })).toBeInTheDocument();
      expect(screen.getByText(/Troubleshooting Common Questions/i)).toBeInTheDocument();
    });

    // Open Account Menu -> About StudyOrbit AI (no Inspect AI Agent Center button)
    fireEvent.click(screen.getByLabelText('Open account menu'));
    fireEvent.click(screen.getByRole('menuitem', { name: /About StudyOrbit AI/i }));
    await waitFor(() => {
      expect(screen.getByText(/How the Multi-Agent System Works/i)).toBeInTheDocument();
      expect(screen.getByText(/Responsible AI-Assisted Learning Notice/i)).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /Inspect AI Agent Center/i })).not.toBeInTheDocument();
    });
  });
});
