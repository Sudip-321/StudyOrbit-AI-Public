import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { NotificationsPage } from '../pages/NotificationsPage';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { TopNavbar } from '../components/layout/TopNavbar';
import { notificationsApi } from '../api/notifications';
import { adminApi } from '../api/admin';
import { authApi } from '../api/auth';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';

// Mock Recharts ResponsiveContainer so charts render predictably in jsdom
vi.mock('recharts', async () => {
  const actual = await vi.importActual<typeof import('recharts')>('recharts');
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 600, height: 240 }}>{children}</div>
    ),
  };
});

describe('Phase 11 - Notifications, Admin Analytics, Announcements, AI Usage & Audit Logs UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('renders NotificationsPage categories, unread badge, and marks notification read', async () => {
    vi.spyOn(notificationsApi, 'list').mockResolvedValue({
      notifications: [
        {
          id: 101,
          notification_type: 'upcoming_exam',
          title: 'Upcoming Examination Alert',
          message: 'Distributed Systems Midterm is in 2 days.',
          priority: 'high',
          action_url: '#/exam-survival',
          metadata_json: {},
          is_read: false,
          created_at: '2026-12-06T12:00:00Z',
        },
        {
          id: 102,
          notification_type: 'admin_announcement',
          title: 'Semester Registration Notice',
          message: 'Verify your enrolled courses.',
          priority: 'normal',
          action_url: '#/notifications',
          metadata_json: {},
          is_read: true,
          created_at: '2026-12-06T10:00:00Z',
        },
      ],
      total: 2,
      unread_count: 1,
      limit: 100,
      offset: 0,
    });

    const markSpy = vi.spyOn(notificationsApi, 'markRead').mockResolvedValue({
      id: 101,
      notification_type: 'upcoming_exam',
      title: 'Upcoming Examination Alert',
      message: 'Distributed Systems Midterm is in 2 days.',
      priority: 'high',
      is_read: true,
      metadata_json: {},
      created_at: '2026-12-06T12:00:00Z',
    });

    render(
      <ThemeProvider>
        <ToastProvider>
          <NotificationsPage onNavigate={vi.fn()} />
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Notifications Center')).toBeInTheDocument();
      expect(screen.getByText('1 Unread')).toBeInTheDocument();
      expect(screen.getByText('Upcoming Examination Alert')).toBeInTheDocument();
      expect(screen.getByText('Semester Registration Notice')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Mark Read/i }));
    await waitFor(() => {
      expect(markSpy).toHaveBeenCalledWith(101);
    });
  });

  it('renders AdminDashboardPage analytics, user detail modal, honest AI usage, announcements, and audit logs', async () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.admin', refresh_token: 'mock.refresh' })
    );
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: true,
      registration_enabled: true,
    });
    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 1,
      email: 'admin@studyorbit.ai',
      full_name: 'Director Admin',
      role: 'admin',
      is_active: true,
      is_email_verified: true,
      created_at: '2026-12-01T10:00:00Z',
    } as any);
    vi.spyOn(adminApi, 'getAIMonitoring').mockResolvedValue({
      total_workflows: 30,
      successful_workflows: 28,
      failed_workflows: 2,
      running_workflows: 0,
      cancelled_workflows: 0,
      total_tokens_consumed: 0,
      estimated_total_cost_usd: 0,
      ai_provider: 'gemini',
      ai_model: 'gemini-3.1-flash-lite-preview',
      provider_connectivity: 'healthy',
      agent_telemetry: [],
      recent_error_categories: {},
    });

    vi.spyOn(adminApi, 'getSystemStats').mockResolvedValue({
      total_users: 12,
      total_students: 10,
      total_admins: 2,
      active_users: 11,
      inactive_users: 1,
      completed_onboarding_count: 8,
      database_connected: true,
      database_latency_ms: 4.2,
      backend_version: '0.1.0',
      backend_system_health: 'healthy',
      database_name: 'studyorbit_db',
      server_time: '2026-12-06T12:00:00Z',
      recent_students: [],
    });

    vi.spyOn(adminApi, 'getDashboardAnalytics').mockResolvedValue({
      days: 30,
      total_users: 12,
      total_students: 10,
      active_users: 11,
      inactive_users: 1,
      total_documents: 24,
      total_study_plans: 9,
      total_assessments: 7,
      total_quizzes_completed: 14,
      total_mock_exams_completed: 3,
      total_viva_completed: 2,
      total_tutor_sessions: 18,
      total_tutor_messages: 90,
      total_workflows: 30,
      successful_workflows: 28,
      failed_workflows: 2,
      workflow_success_rate: 93.3,
      unread_notifications_count: 5,
      active_announcements_count: 1,
      chart_series: [
        {
          date: '2026-12-06',
          label: 'Dec 06',
          ai_workflows: 4,
          documents_uploaded: 2,
          study_sessions_completed: 6,
          assessments_completed: 1,
          tutor_messages: 12,
          failures: 0,
        },
      ],
      agent_breakdown: [],
      recent_activity: [],
      database_connected: true,
      database_latency_ms: 4.2,
      backend_health: 'healthy',
    });

    vi.spyOn(adminApi, 'getSystemInfo').mockResolvedValue({
      backend_availability: 'healthy',
      postgresql_connectivity: true,
      database_name: 'studyorbit_db',
      database_latency_ms: 4.2,
      application_version: '0.1.0',
      environment: 'development',
      server_time: '2026-12-06T12:00:00Z',
      alembic_revision: 'phase11_admin_notif_audit_001',
      table_count: 34,
      latest_backup: null,
    });

    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({
      users: [
        {
          id: 5,
          email: 'student@example.com',
          full_name: 'Aarav Sharma',
          role: 'student',
          is_active: true,
          created_at: '2026-12-01T10:00:00Z',
          course: 'B.Tech CSE',
          university: 'Tech Inst',
          onboarding_completed: true,
          enrolled_subjects_count: 1,
        },
      ],
      total: 1,
      page: 1,
      limit: 10,
      pages: 1,
    });

    vi.spyOn(adminApi, 'getUserDetail').mockResolvedValue({
      id: 5,
      email: 'student@example.com',
      full_name: 'Aarav Sharma',
      role: 'student',
      is_active: true,
      created_at: '2026-12-01T10:00:00Z',
      course: 'B.Tech CSE',
      university: 'Tech Inst',
      semester: 'Sem 7',
      academic_standing: 'Enrolled & Active',
      onboarding_completed: true,
      enrolled_subjects_count: 1,
      subjects: [
        {
          id: 11,
          subject_code: 'CS401',
          subject_name: 'Distributed Systems',
          credits: 4,
          difficulty_level: 'hard',
          target_completion_percentage: 100,
        },
      ],
      documents_count: 3,
      study_plans_count: 2,
      assessments_completed_count: 4,
      tutor_sessions_count: 5,
    });

    vi.spyOn(adminApi, 'getAIUsageDetail').mockResolvedValue({
      days: 30,
      total_requests: 15,
      succeeded_requests: 14,
      failed_requests: 1,
      success_rate: 93.3,
      avg_latency_ms: 820,
      provider_errors_count: 1,
      rate_limit_errors_count: 1,
      token_metadata_available: false,
      pricing_available: false,
      input_tokens: null,
      output_tokens: null,
      total_tokens: null,
      estimated_cost_usd: null,
      metadata_note: 'Provider token counts unavailable; showing Not available.',
      model_breakdown: [],
      agent_breakdown: [],
      recent_errors: [],
    });

    vi.spyOn(adminApi, 'listAnnouncements').mockResolvedValue({
      announcements: [
        {
          id: 1,
          title: 'Final Exam Schedule Update',
          content: 'Check your upcoming sessions.',
          priority: 'high',
          status: 'published',
          target_audience: 'all_students',
          dispatched_count: 10,
          created_at: '2026-12-06T09:00:00Z',
          updated_at: '2026-12-06T09:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      limit: 50,
      pages: 1,
    });

    vi.spyOn(adminApi, 'listAuditLogs').mockResolvedValue({
      logs: [
        {
          id: 99,
          admin_email: 'admin@studyorbit.ai',
          action_type: 'platform_settings_updated',
          target_type: 'platform_settings',
          target_id: '1',
          summary: 'Updated platform upload limits.',
          details_json: {},
          created_at: '2026-12-06T09:30:00Z',
        },
      ],
      total: 1,
      page: 1,
      limit: 15,
      pages: 1,
    });

    render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <AdminDashboardPage initialTab="overview" />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Institutional Director & Governance Console')).toBeInTheDocument();
      expect(screen.getByText('93.3%')).toBeInTheDocument();
    });

    // Health tab displays real Alembic revision instead of hardcoded phase6 string
    fireEvent.click(screen.getByRole('button', { name: 'System Health' }));
    await waitFor(() => {
      expect(screen.getByText('phase11_admin_notif_audit_001')).toBeInTheDocument();
      expect(screen.getByText('34 PostgreSQL relational tables')).toBeInTheDocument();
    });

    // Users tab -> Profile modal
    fireEvent.click(screen.getByRole('button', { name: /User Accounts/i }));
    await waitFor(() => {
      expect(screen.getByText('Aarav Sharma')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Profile/i }));
    await waitFor(() => {
      expect(screen.getByText('Enrolled & Active')).toBeInTheDocument();
      expect(screen.getByText(/CS401 • Distributed Systems/)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));

    // AI Usage tab -> Honest Not available tokens & cost
    fireEvent.click(screen.getByRole('button', { name: 'AI Usage & Quotas' }));
    await waitFor(() => {
      expect(screen.getAllByText('Not available').length).toBeGreaterThanOrEqual(2);
    });

    // Announcements tab
    fireEvent.click(screen.getByRole('button', { name: 'Announcements' }));
    await waitFor(() => {
      expect(screen.getByText('Final Exam Schedule Update')).toBeInTheDocument();
    });

    // Audit Logs tab
    fireEvent.click(screen.getByRole('button', { name: 'Audit Logs' }));
    await waitFor(() => {
      expect(screen.getByText('Updated platform upload limits.')).toBeInTheDocument();
    });
  });

  it('displays numeric unread count in TopNavbar and navigates to Notifications Center', async () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.stu', refresh_token: 'mock.refresh' })
    );
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: true,
      registration_enabled: true,
    });
    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 2,
      email: 'student@studyorbit.ai',
      full_name: 'Student Tester',
      role: 'student',
      is_active: true,
      is_email_verified: true,
      created_at: '2026-12-01T10:00:00Z',
    } as any);

    vi.spyOn(notificationsApi, 'list').mockResolvedValue({
      notifications: [
        {
          id: 1,
          notification_type: 'upcoming_exam',
          title: 'Exam Tomorrow',
          message: 'Revise OS.',
          priority: 'urgent',
          metadata_json: {},
          is_read: false,
          created_at: '2026-12-06T12:00:00Z',
        },
        {
          id: 2,
          notification_type: 'revision_due',
          title: 'Revision Due',
          message: 'Recall Day 3.',
          priority: 'normal',
          metadata_json: {},
          is_read: false,
          created_at: '2026-12-06T11:00:00Z',
        },
      ],
      total: 2,
      unread_count: 2,
      limit: 25,
      offset: 0,
    });

    const onNav = vi.fn();
    render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <TopNavbar
              currentPage="dashboard"
              onNavigate={onNav}
              onOpenMobileSidebar={vi.fn()}
              onOpenSearch={vi.fn()}
            />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('2')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Notifications' }));
    await waitFor(() => {
      expect(screen.getByText('Exam Tomorrow')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /View All Notifications/i }));
    expect(onNav).toHaveBeenCalledWith('notifications');
  });
});
