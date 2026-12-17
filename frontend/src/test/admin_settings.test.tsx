import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AdminSettingsPage } from '../pages/AdminSettingsPage';
import { adminApi } from '../api/admin';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';

describe('Phase 3.4 - AdminSettingsPage Unit & Integration Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();

    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.admin.token', refresh_token: 'mock.admin.refresh' })
    );

    // Mock Admin Profile
    vi.spyOn(adminApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 99,
      email: 'admin@studyorbit.ai',
      full_name: 'Dr. Sudip Admin',
      role: 'admin',
      designation: 'Lead Academic Director',
      organization: 'StudyOrbit AI Institute',
      time_zone: 'Asia/Kolkata',
      preferred_language: 'en',
      avatar_url: '',
      phone_number: '+91 9876543210',
      notification_preferences: {
        notify_new_registrations: true,
        notify_system_errors: true,
        notify_security_alerts: true,
        notify_failed_ai_workflows: true,
        notify_weekly_health_reports: false,
      },
      created_at: '2026-11-25T00:00:00Z',
      updated_at: '2026-11-25T00:00:00Z',
    });

    // Mock Platform Settings
    vi.spyOn(adminApi, 'getPlatformSettings').mockResolvedValue({
      app_name: 'StudyOrbit AI',
      default_language: 'en',
      default_time_zone: 'Asia/Kolkata',
      allow_student_registration: true,
      maintenance_mode: false,
      system_email_notifications: true,
      updated_at: '2026-11-25T00:00:00Z',
    });

    // Mock AI Config
    vi.spyOn(adminApi, 'getAiConfig').mockResolvedValue({
      default_provider: 'gemini',
      default_model: 'gemini-3.1-flash-lite-preview',
      enabled_providers: ['gemini'],
      approved_gemini_models: ['gemini-3.1-flash-lite-preview', 'gemini-flash-lite-latest', 'gemini-3-flash-preview'],
      approved_openai_models: [],
      daily_request_limit_per_user: 100,
      execution_timeout_seconds: 60,
      ai_service_active: true,
      is_provider_configured: true,
      available_providers: [
        {
          provider_id: 'gemini',
          display_name: 'Google Gemini',
          is_active: true,
          is_configured: true,
          available_models: ['gemini-3.1-flash-lite-preview', 'gemini-flash-lite-latest', 'gemini-3-flash-preview'],
          status_label: 'Connected & Approved',
        },
      ],
    });

    // Mock Notification Preferences
    vi.spyOn(adminApi, 'getNotificationPreferences').mockResolvedValue({
      notify_new_registrations: true,
      notify_system_errors: true,
      notify_security_alerts: true,
      notify_failed_ai_workflows: true,
      notify_weekly_health_reports: false,
    });

    // Mock System Info
    vi.spyOn(adminApi, 'getSystemInfo').mockResolvedValue({
      backend_availability: 'healthy',
      postgresql_connectivity: true,
      database_name: 'studyorbit_db',
      database_latency_ms: 1.25,
      application_version: '0.1.0',
      environment: 'development',
      server_time: '2026-11-25T01:00:00Z',
      latest_backup: {
        filename: 'studyorbit_db_pre_cleanup_backup_20261125.sql',
        size_bytes: 209073,
        size_kb: 204.17,
        created_at: '2026-11-25T01:11:00Z',
        status: 'verified',
      },
    });

    // Mock Sessions
    vi.spyOn(adminApi, 'listSessions').mockResolvedValue({
      total_active_sessions: 1,
      sessions: [
        {
          id: 1,
          user_agent: 'Chrome / Windows 11',
          ip_address: '127.0.0.1',
          created_at: '2026-11-25T00:00:00Z',
          expires_at: '2026-12-02T00:00:00Z',
          is_current: true,
        },
      ],
    });

    vi.spyOn(adminApi, 'changePassword').mockResolvedValue({
      message: 'Password updated',
      success: true,
    });
  });

  const renderComponent = () => {
    return render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <AdminSettingsPage />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );
  };

  it('renders dedicated administrator profile with designation and no student GPA or degree fields', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByText('Administrator Settings')).toBeInTheDocument();
      expect(screen.getByText('Administrator Account Information')).toBeInTheDocument();
    });

    // Administrator designations and credentials
    expect(screen.getAllByText('System Administrator').length).toBeGreaterThan(0);
    expect(screen.getByDisplayValue('Dr. Sudip Admin')).toBeInTheDocument();
    expect(screen.getByDisplayValue('admin@studyorbit.ai')).toBeInTheDocument();
    expect(screen.getByDisplayValue('Lead Academic Director')).toBeInTheDocument();
    expect(screen.getByDisplayValue('StudyOrbit AI Institute')).toBeInTheDocument();

    // Verify ABSOLUTELY NO student academic fields exist
    expect(screen.queryByText(/Target GPA/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Current GPA/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Study Availability/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Academic Year/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Semester/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Enrolled Subjects/i)).not.toBeInTheDocument();
  });

  it('allows switching between all 6 settings tabs seamlessly', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Security & Access/i })).toBeInTheDocument();
    });

    // 1. Switch to Security
    fireEvent.click(screen.getByRole('button', { name: /Security & Access/i }));
    expect(screen.getByText(/Change Administrator Password/i)).toBeInTheDocument();
    expect(screen.getByText(/Active Login Sessions/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Two-Factor Authentication/i).length).toBeGreaterThan(0);

    // 2. Switch to Platform Settings
    fireEvent.click(screen.getByRole('button', { name: /Platform Settings/i }));
    expect(screen.getByText(/Institutional Platform Configuration/i)).toBeInTheDocument();
    expect(screen.getByText(/Public Student Self-Registration/i)).toBeInTheDocument();
    expect(screen.getByText(/Platform Maintenance Mode/i)).toBeInTheDocument();

    // 3. Switch to AI Configuration
    fireEvent.click(screen.getByRole('button', { name: /AI Configuration/i }));
    expect(screen.getByText(/AI Provider & Model Configuration/i)).toBeInTheDocument();
    expect(screen.getByText(/Zero Client Secrets/i)).toBeInTheDocument();

    // 4. Switch to Notification Rules
    fireEvent.click(screen.getByRole('button', { name: /Notification Rules/i }));
    expect(screen.getByText(/Administrator Notification Preferences/i)).toBeInTheDocument();
    expect(screen.getByText(/New Student Registrations/i)).toBeInTheDocument();

    // 5. Switch to System Information
    fireEvent.click(screen.getByRole('button', { name: /System Information/i }));
    expect(screen.getByText(/Live PostgreSQL & Backend Telemetry/i)).toBeInTheDocument();
    expect(screen.getByText(/studyorbit_db_pre_cleanup_backup_20261125.sql/i)).toBeInTheDocument();
  });

  it('opens confirmation modal when modifying critical platform safeguards', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Platform Settings/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Platform Settings/i }));

    const regToggle = screen.getByRole('button', { name: /Registration Enabled/i });
    fireEvent.click(regToggle);

    // Confirmation modal appears
    await waitFor(() => {
      expect(screen.getByText('Confirm Safeguard Modification')).toBeInTheDocument();
      expect(
        screen.getByText(/Are you sure you want to suspend student registration/i)
      ).toBeInTheDocument();
    });

    // Cancel dismisses modal
    const cancelBtn = screen.getByRole('button', { name: /Cancel/i });
    fireEvent.click(cancelBtn);
    expect(screen.queryByText('Confirm Safeguard Modification')).not.toBeInTheDocument();
  });

  it('validates password mismatch on the security tab', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Security & Access/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Security & Access/i }));

    const currentPwInput = screen.getByPlaceholderText(/Enter existing password/i);
    const newPwInput = screen.getByPlaceholderText(/Minimum 8 characters/i);
    const confirmPwInput = screen.getByPlaceholderText(/Re-type new password/i);

    fireEvent.change(currentPwInput, { target: { value: 'CurrentPass123!' } });
    fireEvent.change(newPwInput, { target: { value: 'NewPass1234!' } });
    fireEvent.change(confirmPwInput, { target: { value: 'DifferentPass!' } });

    const updateBtn = screen.getByRole('button', { name: /Update Password/i });
    fireEvent.click(updateBtn);

    // Toast triggers error for mismatch without sending API request
    expect(adminApi.changePassword).not.toHaveBeenCalled();
  });
});
