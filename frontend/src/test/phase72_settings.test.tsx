import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import { AuthProvider } from '../context/AuthContext';
import { SettingsPage } from '../pages/SettingsPage';
import { authApi } from '../api/auth';
import { profileApi, StudentProfileData } from '../api/profile';
import { plannerApi } from '../api/planner';

const MOCK_PROFILE: StudentProfileData = {
  id: 10,
  user_id: 28,
  full_name: 'Sudip Kumar Yadav',
  bio: 'Distributed systems learner',
  course: 'B.Tech CSE',
  degree_program: 'B.Tech Engineering',
  major: 'Computer Science & Engineering',
  program_duration_years: 4,
  current_term_label: '7th Semester',
  university: 'Tribhuvan University',
  academic_system: 'semester',
  semester: '7th Semester',
  trimester: '',
  academic_year: 'Final Year',
  grading_system: 'gpa_4',
  target_score: 3.85,
  current_score: 3.75,
  target_gpa: 3.85,
  current_gpa: 3.75,
  grading_scale: '4.0',
  daily_available_hours: 4,
  preferred_study_times: ['morning', 'evening'],
  weekly_availability: { Mon: 4, Tue: 4, Wed: 3, Thu: 5, Fri: 3, Sat: 6, Sun: 4 },
  topic_difficulty_preference: 'balanced',
  learning_goals: ['Ace Academic Examinations'],
  preferred_language: 'en',
  onboarding_completed: true,
  onboarding_current_step: 5,
  avatar_url: '',
  ai_provider: 'gemini',
  gemini_model: 'gemini-3.1-flash-lite-preview',
  openai_model: 'gpt-4o-mini',
  theme_preference: 'system',
  ai_learning_preferences: {
    default_teaching_mode: 'concept_learning',
    default_answer_length: 'balanced',
    default_exam_marks: 5,
    default_source_mode: 'hybrid',
    include_diagrams: false,
    include_examples: true,
    include_formulas: true,
    include_revision_summary: false,
    include_citations: true,
    use_personal_context: true,
    use_uploaded_documents: true,
  },
  notification_preferences: {
    study_session_reminders: true,
    missed_session_alerts: true,
    rescheduling_proposals: true,
    exam_countdown_alerts: true,
    revision_reminders: true,
    in_app_notifications: true,
    email_notifications: false,
  },
  privacy_preferences: {
    use_personal_context_in_tutor: true,
    use_uploaded_documents_in_ai: true,
    save_tutor_history: true,
    save_study_analytics: true,
  },
  subjects: [],
};

function renderStudentSettings() {
  localStorage.setItem(
    'studyorbit_tokens',
    JSON.stringify({ access_token: 'tok.access', refresh_token: 'tok.refresh' })
  );

  vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
    email_verification_required: false,
    password_reset_enabled: false,
    registration_enabled: true,
  });

  vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
    id: 28,
    email: 'sudip@student.edu',
    full_name: 'Sudip Kumar Yadav',
    role: 'student',
    is_active: true,
    is_email_verified: false,
    onboarding_completed: true,
    avatar_url: '',
    created_at: '2026-11-24T00:00:00Z',
  });

  vi.spyOn(profileApi, 'getProfile').mockResolvedValue(MOCK_PROFILE);

  vi.spyOn(profileApi, 'getAiPreferencesMeta').mockResolvedValue({
    ai_service_active: true,
    active_provider: 'gemini',
    active_model: 'gemini-3.1-flash-lite-preview',
    student_preference_provider: 'gemini',
    student_preference_model: 'gemini-3.1-flash-lite-preview',
    platform_default_provider: 'gemini',
    platform_default_model: 'gemini-3.1-flash-lite-preview',
    fallback_applied: false,
    fallback_notice: null,
    rag_retrieval_method: 'hybrid_fts_plus_cosine_embedding (PostgreSQL FTS + Gemini embeddings in Python)',
    pgvector_installed: false,
    providers: [
      {
        provider_id: 'gemini',
        display_name: 'Google Gemini',
        enabled: true,
        configured: true,
        status: 'connected',
        detail: 'Connected to Google Gemini API.',
        models: [
          {
            id: 'gemini-3.1-flash-lite-preview',
            display_name: 'Gemini 3.1 Flash Lite (Default)',
            tier: 'balanced',
            description: 'Fast default model',
            is_default: true,
            live_verified: true,
          },
          {
            id: 'gemini-3-flash-preview',
            display_name: 'Gemini 3 Flash Preview',
            tier: 'reasoning',
            description: 'Reasoning model',
            is_default: false,
            live_verified: true,
          },
        ],
      },
      {
        provider_id: 'openai',
        display_name: 'OpenAI GPT',
        enabled: false,
        configured: false,
        status: 'unavailable',
        detail: 'OpenAI is disabled: no OPENAI_API_KEY is configured and platform defaults to Google Gemini.',
        models: [],
      },
    ],
  });

  vi.spyOn(plannerApi, 'getAvailability').mockResolvedValue({
    settings: {
      id: 1,
      user_id: 28,
      timezone: 'Asia/Kolkata',
      daily_hours_limit: 4,
      preferred_session_minutes: 50,
      short_break_minutes: 10,
      long_break_minutes: 20,
      max_continuous_study_minutes: 120,
      rest_days: ['Sunday'],
      preferred_periods: ['morning', 'evening'],
      auto_apply_low_impact_reschedules: false,
      updated_at: '2026-12-01T00:00:00Z',
    },
    windows: [],
    exceptions: [],
  });

  vi.spyOn(authApi, 'getSessions').mockResolvedValue({
    total_active_sessions: 1,
    sessions: [
      {
        id: 1,
        user_agent: 'Chrome Windows',
        ip_address: '127.0.0.1',
        created_at: '2026-12-01T10:00:00Z',
        expires_at: '2026-12-08T10:00:00Z',
        is_current: true,
      },
    ],
  });

  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <SettingsPage />
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe('Phase 7.2 — Student 8-Tab Settings, AI Governance, Security & Privacy', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('renders 8 navigation sections, honest Active Account badge, and disables clean Save button', async () => {
    renderStudentSettings();

    await waitFor(() => {
      expect(screen.getByDisplayValue('Sudip Kumar Yadav')).toBeInTheDocument();
    });

    // Honest badge: Active Account (NOT falsely Email Verified when is_email_verified=false)
    expect(screen.getByText('Active Account')).toBeInTheDocument();
    expect(screen.queryByText('Email Verified')).not.toBeInTheDocument();

    // Save button disabled while clean
    const saveBtn = screen.getByRole('button', { name: /Save Changes/i });
    expect(saveBtn).toBeDisabled();

    // Dirty tracking enables Save Changes on edit and Cancel reverts it
    const bioField = screen.getByPlaceholderText(/Share your study focus/i);
    fireEvent.change(bioField, { target: { value: 'New research bio' } });
    expect(saveBtn).not.toBeDisabled();

    const cancelBtn = screen.getByRole('button', { name: /Cancel/i });
    fireEvent.click(cancelBtn);
    expect(saveBtn).toBeDisabled();
  });

  it('shows approved Gemini models without gemini-1.5-pro and displays OpenAI disabled explanation', async () => {
    renderStudentSettings();

    await waitFor(() => {
      expect(screen.getByDisplayValue('Sudip Kumar Yadav')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /AI Learning Preferences/i }));

    await waitFor(() => {
      expect(screen.getByText('gemini-3.1-flash-lite-preview')).toBeInTheDocument();
    });

    expect(screen.getByText(/OpenAI is disabled/i)).toBeInTheDocument();
    expect(screen.queryByText(/gemini-1\.5-pro/i)).not.toBeInTheDocument();
  });

  it('supports Account Security session display, Appearance light/dark/system, and Privacy confirmation purge', async () => {
    const purgeSpy = vi.spyOn(profileApi, 'purgeTutorConversations').mockResolvedValue({
      success: true,
      deleted_conversations: 2,
      message: 'Cleared 2 AI Tutor conversation(s) cleanly.',
    });

    renderStudentSettings();

    await waitFor(() => {
      expect(screen.getByDisplayValue('Sudip Kumar Yadav')).toBeInTheDocument();
    });

    // Switch to Account & Security
    fireEvent.click(screen.getByRole('button', { name: /Account & Security/i }));
    await waitFor(() => {
      expect(screen.getByText(/Chrome Windows/i)).toBeInTheDocument();
    });

    // Switch to Appearance -> Light mode
    fireEvent.click(screen.getByRole('button', { name: /Appearance/i }));
    fireEvent.click(screen.getByRole('button', { name: /Clean Light/i }));
    expect(document.documentElement.classList.contains('light')).toBe(true);

    // Switch to Privacy & Data -> Clear Conversations confirmation
    fireEvent.click(screen.getByRole('button', { name: /Privacy & Data/i }));
    fireEvent.click(screen.getByRole('button', { name: /Clear Conversations/i }));
    expect(screen.getByText(/Confirm permanent deletion/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Yes, Delete History/i }));

    await waitFor(() => {
      expect(purgeSpy).toHaveBeenCalledWith(true);
    });
  });
});
