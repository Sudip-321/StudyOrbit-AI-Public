import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { App } from '../App';
import { NotificationsPage } from '../pages/NotificationsPage';
import { AiTutorPage } from '../pages/AiTutorPage';
import { authApi } from '../api/auth';
import { notificationsApi } from '../api/notifications';
import { tutorApi } from '../api/tutor';
import { subjectsApi } from '../api/subjects';
import { documentsApi } from '../api/documents';
import { profileApi } from '../api/profile';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';

describe('Phase 11.1 - Global Viewport Application Shell & Independent Scroll Regions', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.location.hash = '';
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('keeps public landing page free of locked 100dvh app-shell while locking authenticated student shell', async () => {
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: true,
      registration_enabled: true,
    });

    const { unmount } = render(<App />);
    await waitFor(() => {
      expect(screen.queryByTestId('app-shell')).not.toBeInTheDocument();
    });
    unmount();

    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.stu', refresh_token: 'mock.refresh' })
    );
    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 2,
      email: 'student@studyorbit.ai',
      full_name: 'Layout Tester',
      role: 'student',
      is_active: true,
      is_email_verified: true,
      created_at: '2026-12-01T10:00:00Z',
    } as any);
    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 2,
      course: 'B.Tech CSE',
      onboarding_completed: true,
      subjects: [],
      ai_learning_preferences: {},
      notification_preferences: {},
      privacy_preferences: {},
    } as any);
    vi.spyOn(notificationsApi, 'list').mockResolvedValue({
      notifications: [],
      total: 0,
      unread_count: 0,
      limit: 25,
      offset: 0,
    });

    window.location.hash = '#/help';
    render(<App />);

    await waitFor(() => {
      expect(screen.getByTestId('app-shell')).toBeInTheDocument();
    });

    const shell = screen.getByTestId('app-shell');
    const sidebar = screen.getByTestId('app-sidebar');
    const sidebarNav = screen.getByTestId('sidebar-nav-scroll');
    const header = screen.getByTestId('app-header');
    const main = screen.getByTestId('app-main-scroll');

    expect(shell.className).toContain('h-[100dvh]');
    expect(shell.className).toContain('overflow-hidden');
    expect(sidebar.className).toContain('h-[100dvh]');
    expect(sidebar.className).toContain('lg:h-full');
    expect(sidebarNav.className).toContain('overflow-y-auto');
    expect(header.className).toContain('shrink-0');
    expect(main.className).toContain('overflow-y-auto');
    expect(main.className).toContain('min-h-0');
  });

  it('renders NotificationsPage with fixed toolbar and independent scrollable list container', async () => {
    vi.spyOn(notificationsApi, 'list').mockResolvedValue({
      notifications: [
        {
          id: 1,
          notification_type: 'upcoming_exam',
          title: 'Midterm Reminder',
          message: 'Exam in 2 days.',
          priority: 'high',
          metadata_json: {},
          is_read: false,
          created_at: '2026-12-06T12:00:00Z',
        },
      ],
      total: 1,
      unread_count: 1,
      limit: 100,
      offset: 0,
    });

    render(
      <ThemeProvider>
        <ToastProvider>
          <NotificationsPage onNavigate={vi.fn()} />
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('notifications-toolbar')).toBeInTheDocument();
      expect(screen.getByTestId('notifications-scroll-area')).toBeInTheDocument();
    });

    const toolbar = screen.getByTestId('notifications-toolbar');
    const scrollArea = screen.getByTestId('notifications-scroll-area');
    expect(toolbar.className).toContain('shrink-0');
    expect(scrollArea.className).toContain('md:overflow-y-auto');
    expect(scrollArea.className).toContain('md:flex-1');
  });

  it('renders AiTutorPage with flex-full height, independent message scroll, and pauses auto-scroll when reading older messages', async () => {
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([
      {
        id: 1,
        title: 'Algorithms Review',
        subject_id: null,
        selected_document_id: null,
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_archived: false,
        created_at: '2026-12-06T10:00:00Z',
        updated_at: '2026-12-06T10:00:00Z',
      } as any,
    ]);
    vi.spyOn(tutorApi, 'getConversation').mockResolvedValue({
      conversation: {
        id: 1,
        title: 'Algorithms Review',
        subject_id: null,
        selected_document_id: null,
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_archived: false,
        message_count: 2,
        created_at: '2026-12-06T10:00:00Z',
        updated_at: '2026-12-06T10:00:00Z',
      },
      messages: [
        {
          id: 10,
          conversation_id: 1,
          role: 'user',
          content: 'Explain Dijkstra algorithm.',
          status: 'completed',
          prompt_tokens: 5,
          completion_tokens: 0,
          total_tokens: 5,
          citations: [],
          created_at: '2026-12-06T10:00:00Z',
        },
        {
          id: 11,
          conversation_id: 1,
          role: 'assistant',
          content: 'Dijkstra maintains a min-priority queue of shortest distances.',
          status: 'completed',
          prompt_tokens: 5,
          completion_tokens: 12,
          total_tokens: 17,
          citations: [],
          created_at: '2026-12-06T10:01:00Z',
        },
      ],
    } as any);
    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 2,
      ai_learning_preferences: {},
      privacy_preferences: {},
      preferred_language: 'en',
    } as any);

    render(
      <ThemeProvider>
        <ToastProvider>
          <AiTutorPage />
        </ToastProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('tutor-workspace')).toBeInTheDocument();
      expect(screen.getByText(/Dijkstra maintains a min-priority queue/)).toBeInTheDocument();
    });

    const workspace = screen.getByTestId('tutor-workspace');
    const msgScroll = screen.getByTestId('tutor-messages-scroll');
    expect(workspace.className).toContain('h-full');
    expect(workspace.className).toContain('min-h-0');
    expect(msgScroll.className).toContain('overflow-y-auto');

    // Simulate user scrolling up into message history
    Object.defineProperty(msgScroll, 'scrollHeight', { value: 1200, configurable: true });
    Object.defineProperty(msgScroll, 'clientHeight', { value: 400, configurable: true });
    Object.defineProperty(msgScroll, 'scrollTop', { value: 100, configurable: true });
    fireEvent.scroll(msgScroll);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Jump to latest/i })).toBeInTheDocument();
    });
  });
});
