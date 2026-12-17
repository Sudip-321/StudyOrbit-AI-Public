import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AuthPage } from '../pages/AuthPage';
import { SettingsPage } from '../pages/SettingsPage';
import { authApi } from '../api/auth';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';

describe('Phase 3.5 - Email Verification Frontend Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.location.hash = '';
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: true,
      password_reset_enabled: true,
      registration_enabled: true,
    });
  });

  const renderWithProviders = (component: React.ReactNode) => {
    return render(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>{component}</AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    );
  };

  it('renders Check Your Email card after unverified student registration', async () => {
    vi.spyOn(authApi, 'register').mockResolvedValue({
      access_token: '',
      refresh_token: '',
      token_type: 'bearer',
      expires_in_seconds: 0,
      user: {
        id: 101,
        email: 'student.unverified@studyorbit.ai',
        full_name: 'Test Student',
        role: 'student',
        is_active: true,
        is_email_verified: false,
        onboarding_completed: false,
        created_at: '2026-11-25T10:00:00Z',
      },
      message: 'Account created successfully. A verification link has been sent.',
    });

    renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

    // Switch to Register tab
    const registerTab = screen.getByRole('button', { name: /^register$/i });
    fireEvent.click(registerTab);

    // Fill registration form
    fireEvent.change(screen.getByPlaceholderText(/e\.g\. Sudip Kumar Yadav/i), {
      target: { value: 'Test Student' },
    });
    fireEvent.change(screen.getByPlaceholderText(/e\.g\. sudip\.yadav@university\.edu/i), {
      target: { value: 'student.unverified@studyorbit.ai' },
    });
    fireEvent.change(screen.getByPlaceholderText(/Enter password/i), {
      target: { value: 'SecurePassword123!' },
    });
    fireEvent.change(screen.getByPlaceholderText(/Repeat your password/i), {
      target: { value: 'SecurePassword123!' },
    });

    const termsCheckbox = screen.getByRole('checkbox');
    fireEvent.click(termsCheckbox);

    // Submit form
    const submitBtn = screen.getByRole('button', { name: /Register Student Account/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/Check Your Email/i)).toBeInTheDocument();
      expect(screen.getAllByText(/student\.unverified@studyorbit\.ai/i).length).toBeGreaterThan(0);
      expect(screen.getByRole('button', { name: /Resend/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Return to Sign In/i })).toBeInTheDocument();
    });
  });

  it('triggers verification when URL hash contains verify-email token and displays success', async () => {
    window.location.hash = '#/verify-email?token=valid_test_token_12345';

    vi.spyOn(authApi, 'verifyEmail').mockResolvedValue({
      success: true,
      message: 'Email verified successfully!',
      user: {
        id: 202,
        email: 'verified.student@studyorbit.ai',
        full_name: 'Verified Student',
        role: 'student',
        is_active: true,
        is_email_verified: true,
        onboarding_completed: false,
        created_at: '2026-11-25T10:00:00Z',
      },
    });

    renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Email Verified Successfully!/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Sign In to Your Account/i })).toBeInTheDocument();
    });
  });

  it('displays expired link state when verification token has expired', async () => {
    window.location.hash = '#/verify-email?token=expired_token_12345';

    vi.spyOn(authApi, 'verifyEmail').mockRejectedValue({
      code: 'TOKEN_EXPIRED',
      message: 'This verification link has expired.',
      statusCode: 400,
    });

    renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Verification Link Expired/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Send Fresh Verification Link/i })).toBeInTheDocument();
    });
  });

  it('displays invalid link state when verification token is malformed or used', async () => {
    window.location.hash = '#/verify-email?token=used_token_12345';

    vi.spyOn(authApi, 'verifyEmail').mockRejectedValue({
      code: 'TOKEN_ALREADY_USED',
      message: 'This verification link has already been used.',
      statusCode: 400,
    });

    renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Invalid Verification Link/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Sign In to StudyOrbit/i })).toBeInTheDocument();
    });
  });

  it('displays email verification badge in SettingsPage for verified user', async () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'valid.token', refresh_token: 'valid.refresh' })
    );

    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 28,
      email: 'verified.student@studyorbit.ai',
      full_name: 'Verified Student',
      role: 'student',
      is_active: true,
      is_email_verified: true,
      onboarding_completed: true,
      created_at: '2026-11-25T00:00:00Z',
    });

    renderWithProviders(<SettingsPage />);

    await waitFor(() => {
      expect(screen.getByText(/Email Verified/i)).toBeInTheDocument();
    });
  });

  describe('Phase 3.6 - Disabled Email Verification Tests', () => {
    beforeEach(() => {
      vi.clearAllMocks();
      localStorage.clear();
      window.location.hash = '';
      vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
        email_verification_required: false,
        password_reset_enabled: false,
        registration_enabled: true,
      });
    });

    it('navigates student to onboarding immediately without Check Your Email screen when verification is disabled', async () => {
      const mockNavigate = vi.fn();
      vi.spyOn(authApi, 'register').mockResolvedValue({
        access_token: 'valid.access.token',
        refresh_token: 'valid.refresh.token',
        token_type: 'bearer',
        expires_in_seconds: 900,
        user: {
          id: 303,
          email: 'immediate.student@studyorbit.ai',
          full_name: 'Immediate Student',
          role: 'student',
          is_active: true,
          is_email_verified: false,
          onboarding_completed: false,
          created_at: '2026-11-25T12:00:00Z',
        },
        message: 'Account created successfully. You are now logged in.',
      });

      renderWithProviders(<AuthPage onNavigate={mockNavigate} />);

      const registerTab = screen.getByRole('button', { name: /^register$/i });
      fireEvent.click(registerTab);

      fireEvent.change(screen.getByPlaceholderText(/e\.g\. Sudip Kumar Yadav/i), {
        target: { value: 'Immediate Student' },
      });
      fireEvent.change(screen.getByPlaceholderText(/e\.g\. sudip\.yadav@university\.edu/i), {
        target: { value: 'immediate.student@studyorbit.ai' },
      });
      fireEvent.change(screen.getByPlaceholderText(/Enter password/i), {
        target: { value: 'SecurePassword123!' },
      });
      fireEvent.change(screen.getByPlaceholderText(/Repeat your password/i), {
        target: { value: 'SecurePassword123!' },
      });

      const termsCheckbox = screen.getByRole('checkbox');
      fireEvent.click(termsCheckbox);

      const submitBtn = screen.getByRole('button', { name: /Register Student Account/i });
      fireEvent.click(submitBtn);

      await waitFor(() => {
        expect(mockNavigate).toHaveBeenCalledWith('onboarding');
        expect(screen.queryByText(/Check Your Email/i)).not.toBeInTheDocument();
      });
    });

    it('displays Password Reset Temporarily Unavailable when password reset is disabled', async () => {
      renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

      const forgotBtn = screen.getByRole('button', { name: /Forgot password\?/i });
      fireEvent.click(forgotBtn);

      await waitFor(() => {
        expect(screen.getByText(/Password Reset Temporarily Unavailable/i)).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: /Send Reset Instructions/i })).not.toBeInTheDocument();
      });
    });

    it('displays Active Account instead of Verification Pending in SettingsPage when disabled', async () => {
      localStorage.setItem(
        'studyorbit_tokens',
        JSON.stringify({ access_token: 'valid.token', refresh_token: 'valid.refresh' })
      );

      vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
        id: 404,
        email: 'unverified.active@studyorbit.ai',
        full_name: 'Unverified Student',
        role: 'student',
        is_active: true,
        is_email_verified: false,
        onboarding_completed: true,
        created_at: '2026-11-25T00:00:00Z',
      });

      renderWithProviders(<SettingsPage />);

      await waitFor(() => {
        expect(screen.getByText(/Active Account/i)).toBeInTheDocument();
        expect(screen.queryByText(/Verification Pending ⚠/i)).not.toBeInTheDocument();
      });
    });
  });
});
