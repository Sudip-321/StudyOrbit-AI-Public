import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { OnboardingWizard } from '../components/onboarding/OnboardingWizard';
import { AuthPage } from '../pages/AuthPage';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { authApi } from '../api/auth';

const renderWithProviders = (ui: React.ReactElement) => {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>{ui}</AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
};

describe('Phase 3 Onboarding Wizard & Authentication UI Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: true,
      password_reset_enabled: true,
      registration_enabled: true,
    });
  });

  describe('Multi-Step Student Onboarding Wizard', () => {
    it('renders Step 1 (Academic Standing) with pre-filled student parameters', () => {
      renderWithProviders(<OnboardingWizard onComplete={vi.fn()} />);

      expect(screen.getByText(/Step 1: Student Identity & Course Details/i)).toBeInTheDocument();
      expect(screen.getByDisplayValue(/Sudip Kumar Yadav/i)).toBeInTheDocument();
      expect(screen.getByDisplayValue(/B\.Tech Computer Science & Engineering/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Next Step/i })).toBeInTheDocument();
    });

    it('advances through wizard steps and renders multilingual language selectors (English, Hindi, Nepali)', async () => {
      renderWithProviders(<OnboardingWizard onComplete={vi.fn()} />);

      // Step 1 -> Step 2
      fireEvent.click(screen.getByRole('button', { name: /Next Step/i }));
      await waitFor(() => {
        expect(screen.getByText(/Step 2: Enrolled Subjects & Upcoming Exams/i)).toBeInTheDocument();
        expect(screen.getByDisplayValue(/CS-301/i)).toBeInTheDocument();
      });

      // Step 2 -> Step 3
      fireEvent.click(screen.getByRole('button', { name: /Next Step/i }));
      await waitFor(() => {
        expect(screen.getByText(/Step 3: Daily Available Study Hours & Times/i)).toBeInTheDocument();
        expect(screen.getByText(/Target Daily Study Capacity/i)).toBeInTheDocument();
      });

      // Step 3 -> Step 4 (Multilingual choices)
      fireEvent.click(screen.getByRole('button', { name: /Next Step/i }));
      await waitFor(() => {
        expect(screen.getByText(/Step 4: AI Language, Difficulty & Learning Goals/i)).toBeInTheDocument();
        // Verify English, Hindi, and Nepali language buttons
        expect(screen.getByText(/English/i)).toBeInTheDocument();
        expect(screen.getByText(/Hindi \(हिंदी\)/i)).toBeInTheDocument();
        expect(screen.getByText(/Nepali \(नेपाली\)/i)).toBeInTheDocument();
      });

      // Select Nepali language
      const nepaliBtn = screen.getByText(/Nepali \(नेपाली\)/i);
      fireEvent.click(nepaliBtn);

      // Step 4 -> Step 5 (Review & Launch)
      fireEvent.click(screen.getByRole('button', { name: /Next Step/i }));
      await waitFor(() => {
        expect(screen.getByText(/Step 5: Review & Launch Autonomous Study Plan/i)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Launch Autonomous Study Plan/i })).toBeInTheDocument();
      });
    });
  });

  describe('AuthPage Authentication & Password Reset Flow', () => {
    it('renders login tab with forgot password option and opens password reset modal', async () => {
      renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

      expect(screen.getByText(/Sign in to StudyOrbit AI/i)).toBeInTheDocument();
      const forgotBtn = screen.getByRole('button', { name: /Forgot password\?/i });
      expect(forgotBtn).toBeInTheDocument();

      fireEvent.click(forgotBtn);

      await waitFor(() => {
        expect(screen.getByText(/Reset Student Password/i)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Send Reset/i })).toBeInTheDocument();
      });
    });

    it('switches seamlessly to registration tab with degree and major inputs', async () => {
      renderWithProviders(<AuthPage onNavigate={vi.fn()} />);

      const registerTab = screen.getByRole('button', { name: /^Register$/i });
      fireEvent.click(registerTab);

      await waitFor(() => {
        expect(screen.getByText(/Create Student Account/i)).toBeInTheDocument();
        expect(screen.getByLabelText(/Full Name \*/i)).toBeInTheDocument();
        expect(screen.getByLabelText(/Degree Program \/ Major \*/i)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Register Student Account/i })).toBeInTheDocument();
      });
    });
  });
});
