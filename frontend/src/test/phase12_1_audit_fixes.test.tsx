import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { NotificationsPage } from '../pages/NotificationsPage';
import { DashboardPage } from '../pages/DashboardPage';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { notificationsApi } from '../api/notifications';
import { profileApi } from '../api/profile';
import { plannerApi } from '../api/planner';
import { tutorApi } from '../api/tutor';
import { documentsApi } from '../api/documents';
import { learningApi } from '../api/learning';
import { assessmentsApi } from '../api/assessments';
import { learningTwinApi } from '../api/learningTwin';
import { adminApi } from '../api/admin';
import { ToastProvider } from '../context/ToastContext';

const mockUseAuth = vi.fn();

vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('Phase 12.1 Audit Fixes & UI Refinements', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAuth.mockReturnValue({
      user: { id: 1, name: 'Sudip Yadav', email: 'sudip@example.com', role: 'student' },
    });
  });

  it('renders Modal with accessible aria-labelledby and closes on Escape', () => {
    const onClose = vi.fn();
    render(
      <Modal isOpen={true} onClose={onClose} title="Session Details" description="Verify accessibility">
        <p>Modal body content</p>
      </Modal>
    );

    const dialog = screen.getByRole('dialog');
    const heading = screen.getByText('Session Details');
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    expect(dialog).toHaveAttribute('aria-labelledby', heading.id);

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders Badge size="sm" with valid vertical padding token py-0.5', () => {
    render(<Badge size="sm">Active</Badge>);
    const badge = screen.getByText('Active');
    expect(badge.className).toContain('py-0.5');
    expect(badge.className).not.toContain('py-0.2');
  });

  it('routes all notification action_urls accurately and emits sync event on Mark Read', async () => {
    const onNavigate = vi.fn();
    const syncSpy = vi.fn();
    window.addEventListener('studyorbit:notifications-updated', syncSpy);

    vi.spyOn(notificationsApi, 'list').mockResolvedValue({
      notifications: [
        {
          id: 101,
          notification_type: 'assessment_completed',
          title: 'Viva Practice Ready',
          message: 'Review your AI Viva turn rubric.',
          priority: 'high',
          action_url: '/#/viva',
          metadata_json: { timezone: 'UTC' },
          is_read: false,
          read_at: null,
          created_at: '2026-12-07T10:00:00Z',
        },
      ],
      total: 1,
      unread_count: 1,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(notificationsApi, 'markRead').mockResolvedValue({
      id: 101,
      notification_type: 'assessment_completed',
      title: 'Viva Practice Ready',
      message: 'Review your AI Viva turn rubric.',
      priority: 'high',
      action_url: '/#/viva',
      metadata_json: { timezone: 'UTC' },
      is_read: true,
      read_at: '2026-12-07T10:05:00Z',
      created_at: '2026-12-07T10:00:00Z',
    });

    render(<NotificationsPage onNavigate={onNavigate} />);

    await waitFor(() => {
      expect(screen.getByText('Viva Practice Ready')).toBeInTheDocument();
      expect(screen.getByText('Unread')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Open' }));

    await waitFor(() => {
      expect(onNavigate).toHaveBeenCalledWith('viva');
      expect(syncSpy).toHaveBeenCalled();
    });
    window.removeEventListener('studyorbit:notifications-updated', syncSpy);
  });

  it('ignores malformed exam dates without displaying NaN days left on DashboardPage', async () => {
    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 1,
      course: 'B.Tech CSE',
      university: 'Test University',
      semester: 'Sem 7',
      academic_system: 'semester',
      daily_available_hours: 4,
      subjects: [
        { code: 'CS401', name: 'Bad Date Course', credits: 4, difficulty: 'hard', exam_date: 'not-a-date' },
      ],
    } as any);
    vi.spyOn(plannerApi, 'getDashboard').mockResolvedValue(null as any);
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listDecks').mockResolvedValue([]);
    vi.spyOn(assessmentsApi, 'getAnalytics').mockResolvedValue(null as any);
    vi.spyOn(learningTwinApi, 'getTwin').mockResolvedValue(null as any);

    render(<DashboardPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Welcome back, Sudip Yadav!/i)).toBeInTheDocument();
      expect(screen.getByText(/No upcoming exam dates set/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/NaN days left/i)).not.toBeInTheDocument();
  });

  it('shows Not available on AdminDashboardPage AI monitoring when provider pricing is absent', async () => {
    mockUseAuth.mockReturnValue({
      user: { id: 99, name: 'Admin User', email: 'admin@studyorbit.ai', role: 'admin' },
    });
    vi.spyOn(adminApi, 'getSystemStats').mockResolvedValue({
      total_users: 5,
      total_students: 4,
      total_admins: 1,
      active_users: 5,
      inactive_users: 0,
      completed_onboarding_count: 4,
      database_connected: true,
      database_name: 'studyorbit_test_db',
      database_latency_ms: 2.1,
      backend_system_health: 'healthy',
      backend_version: '0.1.0',
      server_time: '2026-12-07T12:00:00Z',
      recent_students: [],
    });
    vi.spyOn(adminApi, 'getDashboardAnalytics').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getSystemInfo').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({ users: [], total: 0, page: 1, limit: 10, pages: 1 });
    vi.spyOn(adminApi, 'getAIMonitoring').mockResolvedValue({
      total_workflows: 3,
      successful_workflows: 3,
      failed_workflows: 0,
      running_workflows: 0,
      cancelled_workflows: 0,
      ai_provider: 'gemini',
      ai_model: 'gemini-3.1-flash-lite-preview',
      provider_connectivity: 'connected',
      total_tokens_consumed: 0,
      estimated_total_cost_usd: 0,
      agent_telemetry: [],
      recent_error_categories: {},
    });
    vi.spyOn(adminApi, 'getSchedulingMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getTutorMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getAssessmentMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getLearningTwinMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getPhase10Monitoring').mockResolvedValue(null as any);

    render(
      <ToastProvider>
        <AdminDashboardPage initialTab="ai-monitoring" />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Total Tokens & Est\. Cost/i)).toBeInTheDocument();
      expect(screen.getAllByText('Not available').length).toBeGreaterThanOrEqual(2);
    });
    expect(screen.queryByText(/\$0\.0000 USD/i)).not.toBeInTheDocument();
  });
});
